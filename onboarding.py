import os
from werkzeug.utils import secure_filename
from flask import Blueprint, render_template, redirect, url_for, request, flash, current_app
from flask_login import login_required, current_user

from models import db, BusinessProfile, INDUSTRIES

onboarding_bp = Blueprint("onboarding", __name__)


@onboarding_bp.route("/onboarding", methods=["GET", "POST"])
@login_required
def step2():
    if current_user.onboarding_complete():
        return redirect(url_for("dashboard.home"))

    if request.method == "POST":
        business_name = request.form.get("business_name", "").strip()
        phone_number = request.form.get("phone_number", "").strip()
        industry = request.form.get("industry", "").strip()
        tagline = request.form.get("tagline", "").strip()

        if not business_name or not phone_number or industry not in INDUSTRIES:
            flash("Please fill in business name, phone number, and a valid industry.", "error")
            return render_template("onboarding.html", industries=INDUSTRIES)

        logo_path = None
        logo_file = request.files.get("logo")
        if logo_file and logo_file.filename:
            filename = secure_filename(f"user{current_user.id}_{logo_file.filename}")
            save_path = os.path.join(current_app.config["UPLOAD_FOLDER"], filename)
            logo_file.save(save_path)
            # NOTE: this is stored as an absolute on-disk path because
            # poster_generator.py opens it directly with PIL. Any template
            # that needs a *public URL* for the logo must build it from
            # os.path.basename(profile.logo_path) via the /media/uploads/
            # route in app.py — do not render logo_path itself as a URL.
            logo_path = save_path

        profile = BusinessProfile(
            user_id=current_user.id,
            business_name=business_name,
            phone_number=phone_number,
            industry=industry,
            tagline=tagline or None,
            logo_path=logo_path,
        )
        db.session.add(profile)
        db.session.commit()

        flash("Business profile created! You're ready to generate posters.", "success")
        return redirect(url_for("dashboard.home"))

    return render_template("onboarding.html", industries=INDUSTRIES)
