import os
import sys
from dotenv import load_dotenv

load_dotenv()

basedir = os.path.abspath(os.path.dirname(__file__))

# When PyInstaller freezes the app, bundled read-only assets (templates,
# css) live in a temp extraction dir (sys._MEIPASS). Writable data (DB,
# uploads, generated posters) must NOT go there — it must go somewhere
# on disk that survives restarts and isn't wiped/read-only.
IS_FROZEN = getattr(sys, "frozen", False)
RESOURCE_DIR = getattr(sys, "_MEIPASS", basedir)

# Desktop mode: set DESKTOP_MODE=1 when running as a packaged desktop app
# (desktop_app.py sets this automatically). Controls where data is stored
# and how images get a public URL for Instagram/Facebook posting.
DESKTOP_MODE = os.environ.get("DESKTOP_MODE", "0") == "1" or IS_FROZEN

# Per-user writable data directory (~/.ai_marketing_os) — used in desktop
# mode instead of the app's own install folder, since that folder may be
# read-only (e.g. Program Files, /Applications).
APP_DATA_DIR = os.environ.get(
    "APP_DATA_DIR", os.path.join(os.path.expanduser("~"), ".ai_marketing_os")
)


def resource_path(relative_path):
    """Path to a bundled read-only asset (templates/static), correct both
    when running from source and when frozen into a onefile executable."""
    return os.path.join(RESOURCE_DIR, relative_path)


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-in-production")

    if DESKTOP_MODE:
        SQLALCHEMY_DATABASE_URI = os.environ.get(
            "DATABASE_URL", f"sqlite:///{os.path.join(APP_DATA_DIR, 'app.db')}"
        )
        UPLOAD_FOLDER = os.path.join(APP_DATA_DIR, "uploads")
        POSTER_FOLDER = os.path.join(APP_DATA_DIR, "posters")
    else:
        SQLALCHEMY_DATABASE_URI = os.environ.get(
            "DATABASE_URL", f"sqlite:///{os.path.join(basedir, 'app.db')}"
        )
        UPLOAD_FOLDER = os.path.join(basedir, "static", "uploads")
        POSTER_FOLDER = os.path.join(basedir, "static", "posters")

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    TEMPLATE_BG_FOLDER = os.path.join(basedir, "static", "templates_bg")
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024  # 8 MB uploads

    # --- Meta (Facebook/Instagram) Graph API ---
    FB_APP_ID = os.environ.get("FB_APP_ID", "")
    FB_APP_SECRET = os.environ.get("FB_APP_SECRET", "")
    FB_REDIRECT_URI = os.environ.get("FB_REDIRECT_URI", "http://localhost:5000/social/callback")
    GRAPH_API_VERSION = "v19.0"

    # Public base URL — only meaningful for a cloud deployment. In desktop
    # mode this is unreachable from Meta's servers, so posting instead uses
    # IMGBB_API_KEY below to get a temporary public URL for each poster.
    PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "http://127.0.0.1:5000")

    # --- Image hosting for desktop mode ---
    # Instagram/Facebook's publish APIs require a publicly reachable image
    # URL. A desktop app running on someone's laptop isn't publicly
    # reachable, so in DESKTOP_MODE the app uploads each poster to imgbb.com
    # (free tier, get a key at https://api.imgbb.com/) to get a temporary
    # public URL just for posting. Leave blank to disable auto-posting and
    # only generate posters locally (still fully usable — just manual
    # posting instead of automatic).
    IMGBB_API_KEY = os.environ.get("IMGBB_API_KEY", "")

    # --- Optional: real AI image generation ---
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")

    DEFAULT_POST_TIME = os.environ.get("DEFAULT_POST_TIME", "09:00")
    SCHEDULER_API_ENABLED = True
