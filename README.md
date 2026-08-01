# AI Marketing OS

A daily-posting SaaS for small businesses: login → tell us your business →
one click generates an on-brand Instagram/Facebook poster + caption and
(optionally) auto-posts it every day, with a daily performance report.
Includes an admin panel for managing users/subscriptions.

## What's included

| Feature | Where |
|---|---|
| Login / signup | `auth.py`, `templates/login.html`, `templates/signup.html` |
| Onboarding form (business name, phone, industry) | `onboarding.py`, `templates/onboarding.html` |
| One-click poster generator (per-industry templates) | `poster_generator.py` |
| Manual offer input | `dashboard.py` → `/offer`, `/generate` |
| Connect Instagram/Facebook (Meta OAuth) | `social_media.py`, `dashboard.py` |
| Daily auto-post scheduler | `scheduler.py` (APScheduler, per-user cron job) |
| Daily performance report | `scheduler.py::generate_report_for_post` |
| Admin panel | `admin.py` (Flask-Admin, at `/admin`) |

## 1. Local setup

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env              # then edit .env, see below
python app.py                     # runs on http://localhost:5000
```

A default admin login is auto-created on first run:
- Email: value of `ADMIN_EMAIL` in `.env` (default `admin@example.com`)
- Password: value of `ADMIN_PASSWORD` in `.env` (default `admin123`)

**Change `ADMIN_PASSWORD` before deploying.** Log in at `/login`, then visit
`/admin` to manage users, subscriptions, posts and reports.

## 2. What works out of the box vs. what needs setup

- **Poster generation** works immediately, no API keys needed — it uses a
  built-in Pillow-based template engine themed per industry (jewellery,
  textiles, restaurant, salon, real estate, electronics, etc.).
- **Instagram/Facebook auto-posting** requires a one-time Meta developer
  setup (below) — without it, users can still generate posters as drafts
  and download/post them manually.
- **Real AI-generated art backgrounds** (optional upgrade) — set
  `OPENAI_API_KEY` in `.env` and `poster_generator.py` will call an image
  model for the background instead of the built-in generator. Swap the
  `generate_ai_background()` function for Stability AI, Ideogram, etc. if
  you prefer another provider.

## 3. Connecting Instagram & Facebook (Meta Graph API)

1. Create an app at https://developers.facebook.com/apps
2. Add products: **Facebook Login for Business** and **Instagram Graph API**
3. Under App Settings → Basic, copy the **App ID** and **App Secret** into
   `.env` as `FB_APP_ID` / `FB_APP_SECRET`
4. Add a valid OAuth redirect URI (must match `FB_REDIRECT_URI` in `.env`,
   e.g. `https://yourapp.onrender.com/social/callback`)
5. Request these permissions for your app (via App Review for production
   use): `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`,
   `instagram_basic`, `instagram_content_publish`, `instagram_manage_insights`
6. Each end user must have a **Facebook Page** with an **Instagram
   Business/Creator account** linked to it — this is a Meta requirement,
   not something this app can bypass.
7. Set `PUBLIC_BASE_URL` in `.env` to your real deployed URL — Meta's
   publish API needs a publicly reachable image URL, not `localhost`.

Users click **"Connect Facebook / Instagram"** on their dashboard, log in
via the Meta OAuth popup, and their pages get linked automatically.

## 4. Deploying

Any host that runs a standard WSGI Python app works (Render, Railway,
Fly.io, a VPS, etc.). Example for a VPS / Docker-less host with gunicorn:

```bash
pip install -r requirements.txt
gunicorn -w 2 -b 0.0.0.0:8000 app:app
```

**Important for production:**
- Switch `DATABASE_URL` to Postgres/MySQL instead of SQLite (SQLite is fine
  for local dev/small pilots, but won't handle concurrent writes well).
- Put the app behind HTTPS (required by Meta's OAuth + Graph API).
- Set a strong random `SECRET_KEY`.
- The APScheduler background scheduler runs **inside the same process** as
  the web server. If you deploy with multiple gunicorn workers, run the
  scheduler in exactly one dedicated worker/process (e.g. a separate
  `worker.py` process using `--preload` off, or a distinct dyno/service)
  to avoid duplicate daily posts. For a single-worker pilot deployment,
  the current setup works as-is.
- Uploaded logos and generated posters are stored on local disk
  (`static/uploads`, `static/posters`). On ephemeral hosts (Render free
  tier, Heroku, etc.) these are wiped on redeploy — swap in S3/Cloudinary
  storage for production persistence.

## 5. Monthly subscription billing

This scaffold includes the subscription **fields** (`User.plan`,
`User.is_active_subscriber`) and gates poster generation on
`is_active_subscriber`, but does not include a payment processor. To add
billing:
- Integrate Stripe (or Razorpay for India) Checkout + webhooks
- On successful payment webhook, set `user.is_active_subscriber = True`
- On subscription cancelled/payment failed webhook, set it to `False`
- Manage/override plans manually anytime via the admin panel

## 7. Running as a desktop app

`desktop_app.py` runs the same Flask backend locally and opens it in a
native OS window (via `pywebview`) instead of a browser tab.

### Run it directly (no packaging)

```bash
pip install -r requirements-desktop.txt
```

**Linux only** — pywebview needs a native GTK or QT webview backend
(not needed on Windows/Mac, which use the OS's built-in webview):
```bash
sudo apt install python3-gi gir1.2-webkit2-4.1   # Debian/Ubuntu
# or: pip install PyQt5 (uses QT backend instead of GTK)
```

Then:
```bash
python desktop_app.py
```
A native window opens showing the app. Data is stored per-user at
`~/.ai_marketing_os/` (database, generated posters, uploaded logos) —
not inside the project folder, so it survives updates/reinstalls.

### Package into a real installable app (.exe / .app / binary)

Build **on the target OS** — PyInstaller doesn't cross-compile, so a
Windows `.exe` must be built on Windows, a macOS `.app` on macOS, etc.

```bash
pip install -r requirements-desktop.txt
pyinstaller desktop_app.spec
```

The output appears in `dist/` — a single executable (`AI Marketing OS.exe`
on Windows, `AI Marketing OS` on Mac/Linux). Double-click to run; ship that
file to users, or wrap it in an installer (Windows: Inno Setup / NSIS;
Mac: create a `.dmg` with `create-dmg`; Linux: an AppImage).

To add a custom icon, put an `.ico` (Windows) or `.icns` (Mac) file in the
project and set `icon="path/to/icon.ico"` in `desktop_app.spec`.

### Desktop-specific limitations vs. the cloud deployment

- **Instagram/Facebook auto-posting**: Meta's publish APIs require a
  *publicly reachable* image URL. A desktop app on someone's laptop has no
  public URL of its own, so in desktop mode the app uploads each generated
  poster to [imgbb.com](https://api.imgbb.com/) (free tier) to get a
  temporary public link just for posting. Set `IMGBB_API_KEY` in `.env` (or
  as an environment variable before launching) to enable this. Without it,
  posters still generate normally — auto-posting just won't have anywhere
  to publish to, and posts stay as local drafts.
- **The scheduler only runs while the app is open.** Unlike the cloud
  deployment, a closed desktop app isn't posting anything — daily
  auto-posting only fires if the app happens to be running at that time.
  If you need guaranteed daily posting regardless of whether a laptop is
  on, keep the cloud (Render/Railway/VPS) deployment for the posting
  backend and use the desktop app as an admin/preview tool instead, or
  have it launch automatically at login (Windows Task Scheduler /
  macOS Login Items / a systemd user service).
- **Multi-user**: the desktop build is meant for a single business owner
  running it on their own machine, not a multi-tenant SaaS. Admin panel and
  multi-user login still work (e.g. useful if you manage several client
  accounts from one machine), but there's no separate "cloud" for user data.



```
ai_marketing_os/
├── app.py                 # Flask app factory / entry point
├── desktop_app.py           # Desktop entry point (pywebview window)
├── desktop_app.spec           # PyInstaller build config
├── image_host.py                # imgbb upload (desktop-mode social posting)
├── config.py               # All configuration (env-driven, desktop-aware)
├── models.py                # SQLAlchemy models
├── auth.py                  # Login / signup / logout
├── onboarding.py             # Step 2: business profile form
├── dashboard.py               # Step 3: generate/post/connect/reports
├── poster_generator.py         # Poster + caption generation engine
├── social_media.py              # Meta Graph API (Instagram + Facebook)
├── scheduler.py                  # Daily auto-post + report jobs
├── admin.py                       # Flask-Admin panel
├── templates/                      # Jinja2 templates
├── static/css/style.css             # Design system
├── static/posters/                   # Generated posters (cloud mode only)
├── static/uploads/                    # Uploaded logos (cloud mode only)
├── requirements.txt                    # Cloud/web deployment deps
├── requirements-desktop.txt              # Adds pywebview + pyinstaller
├── Procfile / runtime.txt                 # Cloud platform deploy config
└── .env.example
```
