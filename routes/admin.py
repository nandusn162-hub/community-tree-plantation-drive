from datetime import date
from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from extensions import db
from models import PlantationDrive, PlantationZone, Sapling, User, Volunteer
from routes.auth import admin_required
from services.seed_service import seed_sample_data

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/")
@admin_required
def admin_panel():
    """Page 18: Administrator Control Panel."""
    users = User.query.order_by(User.created_at.desc()).all()
    zones = PlantationZone.query.order_by(PlantationZone.name.asc()).all()
    drives = PlantationDrive.query.order_by(PlantationDrive.drive_date.desc()).all()
    total_saplings = Sapling.query.count()
    return render_template(
        "admin/panel.html",
        users=users,
        zones=zones,
        drives=drives,
        total_saplings=total_saplings,
    )


@admin_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@admin_required
def toggle_user_status(user_id: int):
    user = User.query.get_or_404(user_id)
    if user.id == g.current_user.id:
        flash("You cannot deactivate your own active admin account.", "warning")
        return redirect(url_for("admin.admin_panel"))
    user.is_active = not user.is_active
    db.session.commit()
    flash(
        f"User '{user.username}' is now {'Active' if user.is_active else 'Inactive'}.",
        "success",
    )
    return redirect(url_for("admin.admin_panel"))


@admin_bp.route("/users/<int:user_id>/role", methods=["POST"])
@admin_required
def update_user_role(user_id: int):
    user = User.query.get_or_404(user_id)
    new_role = request.form.get("role", "volunteer")
    if new_role not in ("admin", "volunteer"):
        flash("Invalid role.", "danger")
        return redirect(url_for("admin.admin_panel"))
    if user.id == g.current_user.id and new_role != "admin":
        flash("You cannot remove your own admin role.", "warning")
        return redirect(url_for("admin.admin_panel"))
    user.role = new_role
    if new_role == "volunteer" and not user.volunteer_profile:
        db.session.add(Volunteer(user_id=user.id, department="Community Volunteer", joined_at=date.today()))
    db.session.commit()
    flash(f"Updated role for '{user.username}' to {new_role}.", "success")
    return redirect(url_for("admin.admin_panel"))


@admin_bp.route("/zones/create", methods=["POST"])
@admin_required
def create_zone():
    name = request.form.get("name", "").strip()
    code = request.form.get("code", "").strip().upper()
    area_description = request.form.get("area_description", "").strip()
    soil_type = request.form.get("soil_type", "Loamy").strip()
    target_saplings = request.form.get("target_saplings", 50, type=int) or 50
    lat_str = request.form.get("latitude", "").strip()
    lng_str = request.form.get("longitude", "").strip()

    if not name or not code:
        flash("Zone name and unique code are required.", "danger")
        return redirect(url_for("admin.admin_panel"))

    if PlantationZone.query.filter((PlantationZone.name == name) | (PlantationZone.code == code)).first():
        flash("A plantation zone with that name or code already exists.", "danger")
        return redirect(url_for("admin.admin_panel"))

    lat = lng = None
    if lat_str and lng_str:
        try:
            lat = float(lat_str)
            lng = float(lng_str)
        except ValueError:
            lat = lng = None

    zone = PlantationZone(
        name=name,
        code=code,
        area_description=area_description,
        soil_type=soil_type,
        target_saplings=max(1, target_saplings),
        latitude=lat,
        longitude=lng,
    )
    db.session.add(zone)
    db.session.commit()
    flash(f"Created plantation zone '{zone.name}' ({zone.code}).", "success")
    return redirect(url_for("admin.admin_panel"))


@admin_bp.route("/seed-sample", methods=["POST"])
@admin_required
def load_sample_data():
    action = request.form.get("action", "seed_if_empty")
    force_reset = action == "reset"
    base_url = request.host_url.rstrip("/")
    seeded = seed_sample_data(force_reset=force_reset, base_url=base_url)
    if seeded:
        flash("Sample plantation dataset loaded into SQLite database.", "success")
    else:
        flash("Database already contains records. Use 'Reset & Reload Sample Data' to re-seed.", "info")
    return redirect(url_for("admin.admin_panel"))
