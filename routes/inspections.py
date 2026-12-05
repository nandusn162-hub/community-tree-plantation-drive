from datetime import date
from flask import (
    Blueprint,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)
from extensions import db
from models import InspectionRecord, PlantationZone, Sapling
from routes.auth import login_required
from services.qr_service import save_uploaded_photo
from services.reminder_service import sync_reminders

inspections_bp = Blueprint("inspections", __name__)


def _suggest_milestone_tag(sapling: Sapling, insp_date: date) -> str:
    days = (insp_date - sapling.plantation_date).days
    for target in (7, 30, 60, 90):
        if abs(days - target) <= 5:
            return f"{target}-Day"
    return "Periodic"


@inspections_bp.route("/")
@login_required
def inspection_log():
    """Page 9: Dated Inspection History Log preserving all historical records."""
    search = request.args.get("q", "").strip()
    condition = request.args.get("condition", "").strip()
    milestone = request.args.get("milestone", "").strip()
    zone_id = request.args.get("zone_id", type=int)
    page = request.args.get("page", 1, type=int)

    query = InspectionRecord.query.join(Sapling)
    if search:
        like_term = f"%{search}%"
        query = query.filter(
            (Sapling.sapling_code.ilike(like_term))
            | (Sapling.species_name.ilike(like_term))
            | (InspectionRecord.inspector_name.ilike(like_term))
        )
    if condition:
        query = query.filter(InspectionRecord.condition == condition)
    if milestone:
        query = query.filter(InspectionRecord.milestone_tag == milestone)
    if zone_id:
        query = query.filter(Sapling.zone_id == zone_id)

    all_records = query.order_by(
        InspectionRecord.inspection_date.desc(), InspectionRecord.id.desc()
    ).all()

    per_page = current_app.config.get("ITEMS_PER_PAGE", 12)
    total_items = len(all_records)
    total_pages = max(1, (total_items + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    records_page = all_records[start : start + per_page]

    # Overdue / due summary for quick action
    all_saplings = Sapling.query.order_by(Sapling.plantation_date.asc()).all()
    overdue_saplings = [
        s
        for s in all_saplings
        if s.current_condition != "Dead"
        and any(m["status"] == "Overdue" for m in s.milestone_progress)
    ]

    zones = PlantationZone.query.order_by(PlantationZone.name.asc()).all()

    return render_template(
        "inspections/log.html",
        records=records_page,
        overdue_saplings=overdue_saplings,
        zones=zones,
        page=page,
        total_pages=total_pages,
        total_items=total_items,
        filters={
            "q": search,
            "condition": condition,
            "milestone": milestone,
            "zone_id": zone_id,
        },
    )


@inspections_bp.route("/add", methods=["GET", "POST"])
@inspections_bp.route("/add/<sapling_code>", methods=["GET", "POST"])
@login_required
def add_inspection(sapling_code: str | None = None):
    """
    Page 10: Add a new dated inspection record.
    Append-only: NEVER deletes or overwrites previous inspection records.
    """
    saplings = Sapling.query.order_by(Sapling.sapling_code.asc()).all()
    selected_sapling = None
    if sapling_code:
        selected_sapling = Sapling.query.filter_by(sapling_code=sapling_code).first()
    elif request.args.get("sapling_id"):
        selected_sapling = Sapling.query.get(request.args.get("sapling_id", type=int))

    if request.method == "POST":
        sapling_id = request.form.get("sapling_id", type=int)
        sapling = Sapling.query.get(sapling_id) if sapling_id else None
        insp_date_str = request.form.get("inspection_date", "").strip()
        condition = request.form.get("condition", "").strip()
        inspector_name = request.form.get("inspector_name", "").strip() or g.current_user.full_name
        notes = request.form.get("notes", "").strip()
        height_str = request.form.get("height_cm", "").strip()
        watering_done = request.form.get("watering_done") == "on"
        watering_details = request.form.get("watering_details", "").strip()
        action_required = request.form.get("action_required", "").strip()
        milestone_tag = request.form.get("milestone_tag", "").strip()

        errors = []
        if not sapling:
            errors.append("Please select a valid sapling.")
        if condition not in ("Alive", "Needs Attention", "Dead"):
            errors.append("Condition must be Alive, Needs Attention, or Dead.")

        try:
            insp_date = date.fromisoformat(insp_date_str) if insp_date_str else date.today()
        except ValueError:
            errors.append("Invalid inspection date.")
            insp_date = date.today()

        height_cm = None
        if height_str:
            try:
                height_cm = float(height_str)
                if height_cm < 0:
                    errors.append("Height cannot be negative.")
            except ValueError:
                errors.append("Height must be numeric (in cm).")

        if sapling and insp_date < sapling.plantation_date:
            errors.append(
                f"Inspection date ({insp_date}) cannot be before plantation date ({sapling.plantation_date})."
            )

        if errors:
            for e in errors:
                flash(e, "danger")
            return (
                render_template(
                    "inspections/add.html",
                    saplings=saplings,
                    selected_sapling=sapling or selected_sapling,
                    today=date.today().isoformat(),
                ),
                400,
            )

        if not milestone_tag or milestone_tag == "Auto":
            milestone_tag = _suggest_milestone_tag(sapling, insp_date)

        photo_file = request.files.get("condition_photo")
        photo_rel_path = None
        if photo_file and photo_file.filename:
            photo_rel_path = save_uploaded_photo(
                photo_file,
                current_app.config["INSPECTION_UPLOAD_FOLDER"],
                prefix=f"{sapling.sapling_code}_insp",
            )
            if photo_rel_path is None:
                flash("Unsupported image format for inspection photo.", "warning")

        record = InspectionRecord(
            sapling_id=sapling.id,
            inspection_date=insp_date,
            condition=condition,
            inspector_name=inspector_name,
            inspector_id=g.current_user.id if g.current_user else None,
            notes=notes,
            photo_path=photo_rel_path,
            height_cm=height_cm,
            watering_done=watering_done,
            watering_details=watering_details,
            action_required=action_required,
            milestone_tag=milestone_tag,
        )
        db.session.add(record)
        db.session.commit()
        sync_reminders([sapling])

        flash(
            f"Inspection logged for {sapling.sapling_code} ({condition}). Previous records preserved.",
            "success",
        )
        return redirect(url_for("saplings.sapling_details", sapling_code=sapling.sapling_code))

    return render_template(
        "inspections/add.html",
        saplings=saplings,
        selected_sapling=selected_sapling,
        today=date.today().isoformat(),
    )
