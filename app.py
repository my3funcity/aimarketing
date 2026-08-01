import os
from flask import Flask, redirect, url_for, send_from_directory
from flask_login import LoginManager, current_user
from flask_wtf import CSRFProtect

from config import Config, resource_path, DESKTOP_MODE
from models import db, User
from auth import auth_bp
from onboarding import onboarding_bp
from dashboard import dashboard_bp
from admin import init_admin
from scheduler import init_scheduler

login_manager = LoginManager()
login_manager.login_view = "auth.login"
csrf = CSRFProtect()


def create_app():
    # template_folder/static_folder point at the bundled, read-only assets
    # (works both running from source and inside a PyInstaller onefile
    # exe). Generated posters and uploaded logos live elsewhere (writable
    # per-user data dir) and are served via the /media routes below.
    app = Flask(
        __name__,
        template_folder=resource_path("templates"),
        static_folder=resource_path("static"),
    )
    app.config.from_object(Config)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(app.config["POSTER_FOLDER"], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(onboarding_bp)
    app.register_blueprint(dashboard_bp)
    init_admin(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    @app.route("/")
    def index():
        if current_user.is_authenticated:
            if current_user.onboarding_complete():
                return redirect(url_for("dashboard.home"))
            return redirect(url_for("onboarding.step2"))
        return redirect(url_for("auth.login"))

    # Generated posters and uploaded logos live in the writable data dir
    # (not the bundled static folder), so they need their own routes.
    @app.route("/media/posters/<path:filename>")
    def media_poster(filename):
        return send_from_directory(app.config["POSTER_FOLDER"], filename)

    @app.route("/media/uploads/<path:filename>")
    def media_upload(filename):
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    with app.app_context():
        db.create_all()
        _ensure_default_admin()

    init_scheduler(app)

    return app


def _ensure_default_admin():
    """Creates a default admin login on first run so /admin is reachable
    immediately. Change this password after first login!"""
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@example.com")
    admin_password = os.environ.get("ADMIN_PASSWORD", "admin123")
    if not User.query.filter_by(email=admin_email).first():
        admin = User(email=admin_email, is_admin=True, plan="pro")
        admin.set_password(admin_password)
        db.session.add(admin)
        db.session.commit()


app = create_app()

if __name__ == "__main__":
    # debug/reloader off in desktop mode — the reloader spawns a second
    # process, which would open two windows / run the scheduler twice.
    app.run(debug=not DESKTOP_MODE, use_reloader=not DESKTOP_MODE,
             host="127.0.0.1" if DESKTOP_MODE else "0.0.0.0", port=5000)

