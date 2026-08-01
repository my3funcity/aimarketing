import uuid
from flask import (Blueprint, render_template, redirect, url_for, request,
                    flash, current_app, session)
from flask_login import login_required, current_user

import social_media
from models import db, Post, DailyReport, SocialAccount
from scheduler import run_daily_job_for_user, reschedule_user

dashboard_bp = Blueprint("dashboard", __name__)


def _require_onboarding():
    if not current_user.onboarding_complete():
        return redirect(url_for("onboarding.step2"))
    return None


@dashboard_bp.route("/dashboard")
@login_required
def home():
    redirect_resp = _require_onboarding()
    if redirect_resp:
        return redirect_resp

    posts = Post.query.filter_by(user_id=current_user.id).order_by(Post.created_at.desc()).limit(10).all()
    reports = DailyReport.query.filter_by(user_id=current_user.id).order_by(DailyReport.created_at.desc()).limit(10).all()
    accounts = SocialAccount.query.filter_by(user_id=current_user.id).all()

    return render_template("dashboard.html", profile=current_user.profile,
                            posts=posts, reports=reports, accounts=accounts)


@dashboard_bp.route("/generate", methods=["POST"])
@login_required
def generate_now():
    """Step 3: the one-click 'generate today's poster' button."""
    redirect_resp = _require_onboarding()
    if redirect_resp:
        return redirect_resp

    offer = request.form.get("offer_text", "").strip()
    if offer:
        current_user.profile.current_offer = offer
        db.session.commit()

    post = run_daily_job_for_user(current_app._get_current_object(), current_user.id)
    if post and post.status == "posted":
        flash("Poster generated and posted to your connected accounts! 🎉", "success")
    elif post and post.status == "draft":
        flash("Poster generated! Connect + enable auto-post to publish it automatically.", "success")
    else:
        flash(f"Poster generated but posting failed: {post.error_message if post else 'unknown error'}", "error")

    return redirect(url_for("dashboard.home"))


@dashboard_bp.route("/offer", methods=["POST"])
@login_required
def update_offer():
    current_user.profile.current_offer = request.form.get("offer_text", "").strip() or None
    db.session.commit()
    flash("Offer updated.", "success")
    return redirect(url_for("dashboard.home"))


@dashboard_bp.route("/settings/schedule", methods=["POST"])
@login_required
def update_schedule():
    profile = current_user.profile
    profile.auto_post_enabled = request.form.get("auto_post_enabled") == "on"
    post_time = request.form.get("post_time", "09:00")
    profile.post_time = post_time
    db.session.commit()
    reschedule_user(current_app._get_current_object(), current_user.id, post_time)
    flash("Schedule updated.", "success")
    return redirect(url_for("dashboard.home"))


# ---------------- Social account connection (Meta OAuth) ----------------

@dashboard_bp.route("/social/connect")
@login_required
def social_connect():
    app_id = current_app.config["FB_APP_ID"]
    if not app_id:
        flash("Facebook/Instagram integration isn't configured yet. "
              "Set FB_APP_ID and FB_APP_SECRET in your .env (see README).", "error")
        return redirect(url_for("dashboard.home"))

    state = uuid.uuid4().hex
    session["oauth_state"] = state
    url = social_media.build_oauth_url(app_id, current_app.config["FB_REDIRECT_URI"], state)
    return redirect(url)


@dashboard_bp.route("/social/callback")
@login_required
def social_callback():
    code = request.args.get("code")
    state = request.args.get("state")
    if not code or state != session.get("oauth_state"):
        flash("Social login failed or was cancelled.", "error")
        return redirect(url_for("dashboard.home"))

    cfg = current_app.config
    try:
        short_token = social_media.exchange_code_for_token(
            cfg["FB_APP_ID"], cfg["FB_APP_SECRET"], cfg["FB_REDIRECT_URI"],
            code, cfg["GRAPH_API_VERSION"])
        long_token = social_media.get_long_lived_token(
            cfg["FB_APP_ID"], cfg["FB_APP_SECRET"], short_token, cfg["GRAPH_API_VERSION"])
        pages = social_media.get_pages(long_token, cfg["GRAPH_API_VERSION"])
    except Exception as e:
        flash(f"Could not connect account: {e}", "error")
        return redirect(url_for("dashboard.home"))

    if not pages:
        flash("No Facebook Pages found on this account. You need a Page "
              "(and an Instagram Business account linked to it) to auto-post.", "error")
        return redirect(url_for("dashboard.home"))

    for page in pages:
        fb_acct = SocialAccount.query.filter_by(
            user_id=current_user.id, platform="facebook", page_id=page["id"]).first()
        if not fb_acct:
            fb_acct = SocialAccount(user_id=current_user.id, platform="facebook",
                                     page_id=page["id"])
            db.session.add(fb_acct)
        fb_acct.page_access_token = page["access_token"]
        fb_acct.account_name = page["name"]

        ig = page.get("instagram_business_account")
        if ig:
            ig_acct = SocialAccount.query.filter_by(
                user_id=current_user.id, platform="instagram",
                ig_business_id=ig["id"]).first()
            if not ig_acct:
                ig_acct = SocialAccount(user_id=current_user.id, platform="instagram",
                                         ig_business_id=ig["id"])
                db.session.add(ig_acct)
            ig_acct.page_access_token = page["access_token"]
            ig_acct.account_name = page["name"] + " (Instagram)"

    db.session.commit()
    flash("Social accounts connected!", "success")
    return redirect(url_for("dashboard.home"))


@dashboard_bp.route("/social/disconnect/<int:account_id>", methods=["POST"])
@login_required
def social_disconnect(account_id):
    acct = SocialAccount.query.filter_by(id=account_id, user_id=current_user.id).first()
    if acct:
        db.session.delete(acct)
        db.session.commit()
        flash("Account disconnected.", "success")
    return redirect(url_for("dashboard.home"))
