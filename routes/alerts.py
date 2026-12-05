from datetime import date
from flask import Blueprint, current_app, flash, g, redirect, render_template, request, url_for
from extensions import db
from models import CareAction, PlantationZone, ReplacementRecord, Sapling
from routes.auth import login_required
from services.alert_service import (
    evaluate_sapling_alerts,
    log_care_action,
    record_dead_replacement,
)
from services.qr_service import generate_sapling_qr
from services.reminder_service import sync_reminders

alerts_bp = Blueprint("alerts", __name__)


@alerts_bp.route("/")
@login_required
def alerts_dashboard():
    """Page 13: Attention Alerts Dashboard with care action & dead replacement workflows."""
    zone_id = request.args.get("zone_id", type=int)
    species = request.args.get("species", "").strip() or None
    status_filter = request.args.get("status", "Open").strip()

    data = evaluate_sapling_alerts(
        zone_id=zone_id,
        species=species,
        status_filter=status_filter,
        include_resolved=True,
    )
    zones = PlantationZone.query.order_by(PlantationZone.name.asc()).all()
    species_list = sorted(
        {row[0] for row in Sapling.query.with_entities(Sapling.species_name).distinct().all()}
    )
    action_history = (
        CareAction.query.join(Sapling)
        .order_by(CareAction.action_date.desc(), CareAction.id.desc())
        .limit(20)
        .all()
    )
    replacement_history = (
        ReplacementRecord.query.order_by(
            ReplacementRecord.replacement_date.desc(), ReplacementRecord.id.desc()
        )
        .limit(15)
        .all()
    )

    return render_template(
        "alerts.html",
        alerts=data["alerts"],
        counts=data["counts"],
        zones=zones,
        species_list=species_list,
        action_history=action_history,
        replacement_history=replacement_history,
        filters={"zone_id": zone_id, "species": species or "", "status": status_filter},
    )


@alerts_bp.route("/care-action", methods=["POST"])
@login_required
def add_care_action():
    """Record a care/maintenance action taken and mark alert status."""
    sapling_id = request.form.get("sapling_id", type=int)
    sapling = Sapling.query.get_or_404(sapling_id)
    alert_type = request.form.get("alert_type", "Maintenance").strip()
    action_taken = request.form.get("action_taken", "").strip()
    performed_by = request.form.get("performed_by", "").strip() or g.current_user.full_name
    status = request.form.get("status", "Resolved").strip()
    notes = request.form.get("notes", "").strip()

    if not action_taken:
        flash("Please describe the care action taken.", "danger")
        return redirect(url_for("alerts.alerts_dashboard"))

    if status not in ("Open", "In Progress", "Resolved"):
        status = "Resolved"

    log_care_action(
        sapling=sapling,
        alert_type=alert_type,
        action_taken=action_taken,
        performed_by=performed_by,
        status=status,
        notes=notes,
    )
    flash(
        f"Care action logged for {sapling.sapling_code} ({status}).",
        "success",
    )
    return redirect(url_for("alerts.alerts_dashboard"))


@alerts_bp.route("/replace-dead", methods=["POST"])
@login_required
def replace_dead_sapling():
    """Record replacement of a dead sapling and optionally create a new replacement sapling."""
    original_id = request.form.get("original_sapling_id", type=int)
    original = Sapling.query.get_or_404(original_id)

    new_code = request.form.get("new_sapling_code", "").strip().upper()
    new_species = request.form.get("new_species_name", "").strip() or original.species_name
    reason = request.form.get("reason", "").strip() or "Replaced dead sapling"
    replaced_by = request.form.get("replaced_by", "").strip() or g.current_user.full_name
    notes = request.form.get("notes", "").strip()

    new_sapling = None
    if new_code:
        if Sapling.query.filter_by(sapling_code=new_code).first():
            flash(f"Sapling ID '{new_code}' already exists. Choose a unique ID.", "danger")
            return redirect(url_for("alerts.alerts_dashboard"))

        new_sapling = Sapling(
            sapling_code=new_code,
            species_name=new_species,
            location_detail=f"{original.location_detail} (Replacement)",
            zone_id=original.zone_id,
            plantation_date=date.today(),
            planter_name=replaced_by,
            volunteer_id=g.current_user.volunteer_profile.id
            if g.current_user and g.current_user.volunteer_profile
            else original.volunteer_id,
            drive_id=original.drive_id,
            latitude=original.latitude,
            longitude=original.longitude,
            watering_interval_days=original.watering_interval_days,
        )
        target_url = url_for("saplings.sapling_details", sapling_code=new_code, _external=True)
        new_sapling.qr_code_path = generate_sapling_qr(
            new_code, target_url, current_app.config["QR_CODE_FOLDER"]
        )
        db.session.add(new_sapling)
        db.session.flush()

    record_dead_replacement(
        original_sapling=original,
        new_sapling=new_sapling,
        reason=reason,
        replaced_by=replaced_by,
        notes=notes,
    )
    if new_sapling:
        sync_reminders([new_sapling])

    flash(
        f"Replacement recorded for dead sapling {original.sapling_code}."
        + (f" Registered new sapling {new_sapling.sapling_code}." if new_sapling else ""),
        "success",
    )
    return redirect(url_for("alerts.alerts_dashboard"))
