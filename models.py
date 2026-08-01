from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

INDUSTRIES = [
    "jewellery", "textiles", "restaurant", "salon_spa", "real_estate",
    "electronics", "fashion_apparel", "grocery_supermarket", "gym_fitness",
    "bakery", "automobile", "furniture", "education", "other",
]


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    is_active_subscriber = db.Column(db.Boolean, default=True)  # SaaS subscription flag
    plan = db.Column(db.String(50), default="trial")  # trial / basic / pro
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    profile = db.relationship("BusinessProfile", backref="user", uselist=False,
                               cascade="all, delete-orphan")
    social_accounts = db.relationship("SocialAccount", backref="user",
                                       cascade="all, delete-orphan")
    posts = db.relationship("Post", backref="user", cascade="all, delete-orphan")
    reports = db.relationship("DailyReport", backref="user", cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def onboarding_complete(self):
        return self.profile is not None


class BusinessProfile(db.Model):
    __tablename__ = "business_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    business_name = db.Column(db.String(200), nullable=False)
    phone_number = db.Column(db.String(30), nullable=False)
    industry = db.Column(db.String(50), nullable=False)
    logo_path = db.Column(db.String(300), nullable=True)
    brand_color = db.Column(db.String(20), default="#111827")
    tagline = db.Column(db.String(200), nullable=True)

    auto_post_enabled = db.Column(db.Boolean, default=False)
    post_time = db.Column(db.String(5), default="09:00")  # "HH:MM"

    current_offer = db.Column(db.String(300), nullable=True)  # manual offer text

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class SocialAccount(db.Model):
    __tablename__ = "social_accounts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    platform = db.Column(db.String(20), nullable=False)  # 'instagram' or 'facebook'
    page_id = db.Column(db.String(100), nullable=True)          # FB Page ID
    ig_business_id = db.Column(db.String(100), nullable=True)   # IG Business Account ID
    page_access_token = db.Column(db.Text, nullable=True)       # long-lived token
    account_name = db.Column(db.String(200), nullable=True)
    connected_at = db.Column(db.DateTime, default=datetime.utcnow)


class Post(db.Model):
    __tablename__ = "posts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)

    poster_path = db.Column(db.String(300), nullable=False)
    caption = db.Column(db.Text, nullable=True)
    offer_text = db.Column(db.String(300), nullable=True)

    status = db.Column(db.String(20), default="draft")
    # draft / scheduled / posted / failed

    scheduled_for = db.Column(db.DateTime, nullable=True)
    posted_at = db.Column(db.DateTime, nullable=True)

    fb_post_id = db.Column(db.String(150), nullable=True)
    ig_media_id = db.Column(db.String(150), nullable=True)
    error_message = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class DailyReport(db.Model):
    __tablename__ = "daily_reports"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey("posts.id"), nullable=True)

    report_date = db.Column(db.Date, default=datetime.utcnow)
    platform = db.Column(db.String(20), nullable=True)

    reach = db.Column(db.Integer, default=0)
    impressions = db.Column(db.Integer, default=0)
    likes = db.Column(db.Integer, default=0)
    comments = db.Column(db.Integer, default=0)
    saved = db.Column(db.Integer, default=0)

    summary_text = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
