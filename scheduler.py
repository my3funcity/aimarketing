import os
import random
from datetime import datetime

from flask import has_app_context
from apscheduler.schedulers.background import BackgroundScheduler

import social_media
from poster_generator import generate_poster, generate_caption
from models import db, User, BusinessProfile, SocialAccount, Post, DailyReport

scheduler = BackgroundScheduler()


def _get_image_url(app, poster_filename, poster_abs_path):
    """Returns a publicly reachable URL for a poster so Meta's servers can
    fetch it. In a normal cloud deployment that's just PUBLIC_BASE_URL +
    the app's own /media route. In desktop mode, localhost isn't reachable
    from Meta's servers, so we upload to imgbb.com instead for a temporary
    public link (requires IMGBB_API_KEY)."""
    if app.config.get("DESKTOP_MODE") and app.config.get("IMGBB_API_KEY"):
        from image_host import upload_to_imgbb
        hosted_url = upload_to_imgbb(poster_abs_path, app.config["IMGBB_API_KEY"])
        if hosted_url:
            return hosted_url
    base = app.config["PUBLIC_BASE_URL"].rstrip("/")
    return f"{base}/media/posters/{poster_filename}"


def run_daily_job_for_user(app, user_id):
    """Generates a poster, posts it to connected socials, logs a report.
    Called by the scheduler daily per-user (background thread, no request
    context), and also callable directly from the dashboard's 'Generate &
    Post Now' button (already inside a request/app context) — so we only
    push a new app context when one isn't already active, otherwise
    popping a nested context here would expire/detach the returned ORM
    object before the caller can read it."""
    ctx = None
    if not has_app_context():
        ctx = app.app_context()
        ctx.push()
    try:
        user = User.query.get(user_id)
        if not user or not user.is_active_subscriber:
            return None
        profile = user.profile
        if not profile:
            return None

        poster_path = generate_poster(
            business_name=profile.business_name,
            industry=profile.industry,
            tagline=profile.tagline,
            offer_text=profile.current_offer,
            logo_path=profile.logo_path,
            output_dir=app.config["POSTER_FOLDER"],
            openai_api_key=app.config.get("OPENAI_API_KEY") or None,
        )
        caption = generate_caption(profile.business_name, profile.industry,
                                    profile.current_offer)

        relative_poster = os.path.basename(poster_path)
        post = Post(
            user_id=user.id,
            poster_path=relative_poster,
            caption=caption,
            offer_text=profile.current_offer,
            status="scheduled",
            scheduled_for=datetime.utcnow(),
        )
        db.session.add(post)
        db.session.commit()

        if not profile.auto_post_enabled:
            post.status = "draft"
            db.session.commit()
            return post

        image_url = _get_image_url(app, relative_poster, poster_path)
        accounts = SocialAccount.query.filter_by(user_id=user.id).all()
        any_success, errors = False, []

        if not accounts:
            errors.append("Auto-post is on but no Facebook/Instagram account is connected.")

        for acct in accounts:
            try:
                if acct.platform == "instagram" and acct.ig_business_id:
                    media_id = social_media.publish_to_instagram(
                        acct.ig_business_id, acct.page_access_token,
                        image_url, caption, app.config["GRAPH_API_VERSION"])
                    post.ig_media_id = media_id
                    any_success = True
                elif acct.platform == "facebook" and acct.page_id:
                    fb_id = social_media.publish_to_facebook_page(
                        acct.page_id, acct.page_access_token,
                        image_url, caption, app.config["GRAPH_API_VERSION"])
                    post.fb_post_id = fb_id
                    any_success = True
            except Exception as e:
                errors.append(f"{acct.platform}: {e}")

        post.status = "posted" if any_success else "failed"
        post.posted_at = datetime.utcnow() if any_success else None
        post.error_message = "; ".join(errors) if errors else None
        db.session.commit()

        generate_report_for_post(app, post)
        return post
    finally:
        if ctx is not None:
            ctx.pop()


def generate_report_for_post(app, post):
    """Pulls real insights if the post succeeded on a connected platform,
    otherwise stores a placeholder report (e.g. draft-only accounts).
    Always called from within run_daily_job_for_user's active context."""
    user = User.query.get(post.user_id)
    accounts = {a.platform: a for a in SocialAccount.query.filter_by(user_id=user.id)}

    if post.ig_media_id and "instagram" in accounts:
        try:
            stats = social_media.get_instagram_insights(
                post.ig_media_id, accounts["instagram"].page_access_token,
                app.config["GRAPH_API_VERSION"])
        except Exception:
            stats = {}
        report = DailyReport(
            user_id=user.id, post_id=post.id, platform="instagram",
            reach=stats.get("reach", 0), impressions=stats.get("impressions", 0),
            likes=stats.get("likes", 0), comments=stats.get("comments", 0),
            saved=stats.get("saved", 0),
            summary_text=_summary_text(user, stats),
        )
        db.session.add(report)

    if post.fb_post_id and "facebook" in accounts:
        try:
            stats = social_media.get_facebook_post_insights(
                post.fb_post_id, accounts["facebook"].page_access_token,
                app.config["GRAPH_API_VERSION"])
        except Exception:
            stats = {}
        report = DailyReport(
            user_id=user.id, post_id=post.id, platform="facebook",
            likes=stats.get("likes", 0), comments=stats.get("comments", 0),
            summary_text=_summary_text(user, stats),
        )
        db.session.add(report)

    if post.status != "posted":
        report = DailyReport(
            user_id=user.id, post_id=post.id, platform="none",
            summary_text=f"Poster generated but not auto-posted "
                         f"(status: {post.status}). "
                         f"{post.error_message or 'Connect a social account and enable auto-post.'}",
        )
        db.session.add(report)

    db.session.commit()


def _summary_text(user, stats):
    if not stats:
        return "Post published successfully. Insights will appear once Meta reports data (usually within a few hours)."
    return (f"Today's post reached {stats.get('reach', stats.get('likes', 0))} people, "
            f"got {stats.get('likes', 0)} likes and {stats.get('comments', 0)} comments.")


def schedule_all_users(app):
    """Registers/refreshes one daily cron job per user based on their
    saved post_time. Call this at startup and whenever a profile's
    post_time changes."""
    with app.app_context():
        profiles = BusinessProfile.query.all()
        for profile in profiles:
            job_id = f"daily_post_user_{profile.user_id}"
            scheduler.remove_job(job_id) if scheduler.get_job(job_id) else None
            hour, minute = map(int, profile.post_time.split(":"))
            scheduler.add_job(
                func=run_daily_job_for_user, args=[app, profile.user_id],
                trigger="cron", hour=hour, minute=minute, id=job_id,
                replace_existing=True,
            )


def reschedule_user(app, user_id, post_time):
    job_id = f"daily_post_user_{user_id}"
    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)
    hour, minute = map(int, post_time.split(":"))
    scheduler.add_job(
        func=run_daily_job_for_user, args=[app, user_id],
        trigger="cron", hour=hour, minute=minute, id=job_id,
        replace_existing=True,
    )


def init_scheduler(app):
    if not scheduler.running:
        schedule_all_users(app)
        scheduler.start()
