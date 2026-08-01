from flask import redirect, url_for, request, flash
from flask_login import current_user
from flask_admin import Admin, AdminIndexView, expose
from flask_admin.contrib.sqla import ModelView

from models import db, User, BusinessProfile, SocialAccount, Post, DailyReport


class SecureModelView(ModelView):
    def is_accessible(self):
        return current_user.is_authenticated and current_user.is_admin

    def inaccessible_callback(self, name, **kwargs):
        flash("Admin access required.", "error")
        return redirect(url_for("auth.login", next=request.url))


class UserAdminView(SecureModelView):
    column_list = ("id", "email", "plan", "is_active_subscriber", "is_admin", "created_at")
    column_searchable_list = ("email",)
    column_filters = ("plan", "is_active_subscriber", "is_admin")
    form_excluded_columns = ("password_hash", "profile", "social_accounts", "posts", "reports")
    can_create = False  # create users via /signup


class BusinessProfileAdminView(SecureModelView):
    column_list = ("id", "business_name", "industry", "phone_number",
                   "auto_post_enabled", "post_time", "current_offer", "user")
    column_searchable_list = ("business_name", "phone_number")
    column_filters = ("industry", "auto_post_enabled")


class SocialAccountAdminView(SecureModelView):
    column_list = ("id", "user", "platform", "account_name", "connected_at")
    column_filters = ("platform",)
    form_excluded_columns = ("page_access_token",)  # never edit tokens in UI


class PostAdminView(SecureModelView):
    column_list = ("id", "user", "status", "offer_text", "scheduled_for",
                   "posted_at", "error_message")
    column_filters = ("status",)
    column_searchable_list = ("caption",)


class DailyReportAdminView(SecureModelView):
    column_list = ("id", "user", "platform", "report_date", "reach",
                   "impressions", "likes", "comments", "saved")
    column_filters = ("platform", "report_date")


class SecureAdminIndexView(AdminIndexView):
    @expose("/")
    def index(self):
        if not (current_user.is_authenticated and current_user.is_admin):
            flash("Admin access required.", "error")
            return redirect(url_for("auth.login", next=request.url))

        stats = {
            "total_users": User.query.count(),
            "active_subscribers": User.query.filter_by(is_active_subscriber=True).count(),
            "total_posts": Post.query.count(),
            "posted_today": Post.query.filter_by(status="posted").count(),
            "connected_accounts": SocialAccount.query.count(),
        }
        return self.render("admin/dashboard.html", stats=stats)


def init_admin(app):
    admin = Admin(app, name="AI Marketing OS Admin", template_mode="bootstrap4",
                   index_view=SecureAdminIndexView(url="/admin"))
    admin.add_view(UserAdminView(User, db.session, name="Users"))
    admin.add_view(BusinessProfileAdminView(BusinessProfile, db.session, name="Business Profiles"))
    admin.add_view(SocialAccountAdminView(SocialAccount, db.session, name="Social Accounts"))
    admin.add_view(PostAdminView(Post, db.session, name="Posts"))
    admin.add_view(DailyReportAdminView(DailyReport, db.session, name="Daily Reports"))
    return admin
