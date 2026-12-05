from datetime import date
from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from extensions import db
from models import DriveParticipant, PlantationDrive, PlantationZone
from routes.auth import admin_required, login_required

drives_bp = Blueprint("drives", __name__)


@drives_bp.route("/")
def list_drives():
    """Page 15: Plantation Drives, Events & Community Progress."""
    drives = PlantationDrive.query.order_by(PlantationDrive.drive_date.desc()).all()
    zones = PlantationZone.query.order_by(PlantationZone.name.asc()).all()

    drive_cards = []
    for d in drives:
        planted_count = len(d.saplings)
        alive_count = sum(1 for s in d.saplings if s.current_condition == "Alive")
        progress_pct = min(100, round((planted_count / d.target_count) * 100, 1)) if d.target_count else 0.0
        joined = False
        if g.get("current_user") and g.current_user.volunteer_profile:
            vid = g.current_user.volunteer_profile.id
            joined = any(p.volunteer_id == vid for p in d.participants)
        drive_cards.append(
            {
                "drive": d,
                "planted_count": planted_count,
                "alive_count": alive_count,
                "progress_pct": progress_pct,
                "participant_count": len(d.participants),
                "joined": joined,
            }
        )

    return render_template("drives/list.html", drive_cards=drive_cards, zones=zones)


@drives_bp.route("/<int:drive_id>/join", methods=["POST"])
@login_required
def join_drive(drive_id: int):
    """Allow an authenticated volunteer to participate in a plantation drive."""
    drive = PlantationDrive.query.get_or_404(drive_id)
    if not g.current_user.volunteer_profile:
        flash("Only volunteer profiles can enroll in drives.", "warning")
        return redirect(url_for("drives.list_drives"))

    vid = g.current_user.volunteer_profile.id
    existing = DriveParticipant.query.filter_by(drive_id=drive.id, volunteer_id=vid).first()
    if existing:
        flash(f"You are already registered for '{drive.title}'.", "info")
    else:
        role_in_drive = request.form.get("role_in_drive", "Planter & Caretaker").strip() or "Planter & Caretaker"
        db.session.add(
            DriveParticipant(drive_id=drive.id, volunteer_id=vid, role_in_drive=role_in_drive)
        )
        db.session.commit()
        flash(f"Successfully joined '{drive.title}'!", "success")
    return redirect(url_for("drives.list_drives"))


@drives_bp.route("/create", methods=["POST"])
@admin_required
def create_drive():
    """Admin creation of a new community plantation drive."""
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    drive_date_str = request.form.get("drive_date", "").strip()
    location = request.form.get("location", "").strip()
    zone_id = request.form.get("zone_id", type=int)
    organizer_name = request.form.get("organizer_name", "").strip() or g.current_user.full_name
    target_count = request.form.get("target_count", 50, type=int) or 50
    status = request.form.get("status", "Upcoming").strip()

    if not title or not location:
        flash("Drive title and location are required.", "danger")
        return redirect(url_for("drives.list_drives"))

    try:
        d_date = date.fromisoformat(drive_date_str) if drive_date_str else date.today()
    except ValueError:
        d_date = date.today()

    drive = PlantationDrive(
        title=title,
        description=description,
        drive_date=d_date,
        location=location,
        zone_id=zone_id if zone_id else None,
        organizer_name=organizer_name,
        target_count=max(1, target_count),
        status=status if status in ("Upcoming", "Active", "Completed") else "Upcoming",
    )
    db.session.add(drive)
    db.session.commit()
    flash(f"Plantation drive '{drive.title}' created.", "success")
    return redirect(url_for("drives.list_drives"))
