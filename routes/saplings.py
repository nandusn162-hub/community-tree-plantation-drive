from datetime import date, datetime
import os
from flask import (
    Blueprint,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from extensions import db
from models import PlantationDrive, PlantationZone, Sapling, Volunteer
from routes.auth import login_required
from services.qr_service import generate_sapling_qr, save_uploaded_photo
from services.reminder_service import sync_reminders

saplings_bp = Blueprint("saplings", __name__)


def _suggest_next_sapling_code() -> str:
    year = date.today().year
    prefix = f"SAP-{year}-"
    existing = (
        Sapling.query.filter(Sapling.sapling_code.like(f"{prefix}%"))
        .order_by(Sapling.id.desc())
        .all()
    )
    max_num = 0
    for s in existing:
        tail = s.sapling_code.replace(prefix, "")
        if tail.isdigit():
            max_num = max(max_num, int(tail))
    return f"{prefix}{max_num + 1:04d}"


@saplings_bp.route("/")
@login_required
def list_saplings():
    """Page 5: Centralized Sapling Registry with search, multi-filters, and pagination."""
    search = request.args.get("q", "").strip()
    zone_id = request.args.get("zone_id", type=int)
    planter = request.args.get("planter", "").strip()
    date_from = request.args.get("date_from", "").strip()
    date_to = request.args.get("date_to", "").strip()
    condition_filter = request.args.get("condition", "").strip()
    page = request.args.get("page", 1, type=int)

    query = Sapling.query
    if search:
        like_term = f"%{search}%"
        query = query.filter(
            (Sapling.sapling_code.ilike(like_term))
            | (Sapling.species_name.ilike(like_term))
            | (Sapling.location_detail.ilike(like_term))
        )
    if zone_id:
        query = query.filter(Sapling.zone_id == zone_id)
    if planter:
        query = query.filter(Sapling.planter_name.ilike(f"%{planter}%"))
    if date_from:
        try:
            query = query.filter(Sapling.plantation_date >= date.fromisoformat(date_from))
        except ValueError:
            pass
    if date_to:
        try:
            query = query.filter(Sapling.plantation_date <= date.fromisoformat(date_to))
        except ValueError:
            pass

    all_matching = query.order_by(Sapling.plantation_date.desc(), Sapling.id.desc()).all()

    if condition_filter:
        all_matching = [s for s in all_matching if s.current_condition == condition_filter]

    per_page = current_app.config.get("ITEMS_PER_PAGE", 12)
    total_items = len(all_matching)
    total_pages = max(1, (total_items + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    saplings_page = all_matching[start : start + per_page]

    zones = PlantationZone.query.order_by(PlantationZone.name.asc()).all()
    planters = sorted({row[0] for row in db.session.query(Sapling.planter_name).distinct().all()})

    return render_template(
        "saplings/list.html",
        saplings=saplings_page,
        zones=zones,
        planters=planters,
        page=page,
        total_pages=total_pages,
        total_items=total_items,
        filters={
            "q": search,
            "zone_id": zone_id,
            "planter": planter,
            "date_from": date_from,
            "date_to": date_to,
            "condition": condition_filter,
        },
    )


@saplings_bp.route("/register", methods=["GET", "POST"])
@login_required
def register_sapling():
    """Page 6: Register New Sapling with interactive coordinate picker & automatic QR generation."""
    zones = PlantationZone.query.order_by(PlantationZone.name.asc()).all()
    drives = PlantationDrive.query.order_by(PlantationDrive.drive_date.desc()).all()
    volunteers = Volunteer.query.all()
    suggested_code = _suggest_next_sapling_code()

    if request.method == "POST":
        sapling_code = (request.form.get("sapling_code", "").strip().upper() or suggested_code)
        species_name = request.form.get("species_name", "").strip()
        location_detail = request.form.get("location_detail", "").strip()
        zone_id = request.form.get("zone_id", type=int)
        plantation_date_str = request.form.get("plantation_date", "").strip()
        planter_name = request.form.get("planter_name", "").strip()
        volunteer_id = request.form.get("volunteer_id", type=int)
        drive_id = request.form.get("drive_id", type=int)
        lat_str = request.form.get("latitude", "").strip()
        lng_str = request.form.get("longitude", "").strip()
        watering_days = request.form.get("watering_interval_days", 7, type=int) or 7

        errors = []
        if not sapling_code:
            errors.append("Unique Sapling ID is required.")
        elif Sapling.query.filter_by(sapling_code=sapling_code).first():
            errors.append(f"Sapling ID '{sapling_code}' already exists.")
        if not species_name:
            errors.append("Species name is required.")
        if not location_detail:
            errors.append("Location description is required.")
        if not zone_id or not PlantationZone.query.get(zone_id):
            errors.append("Please select a valid plantation zone.")
        if not planter_name:
            errors.append("Planter / volunteer name is required.")

        try:
            p_date = date.fromisoformat(plantation_date_str) if plantation_date_str else date.today()
        except ValueError:
            errors.append("Invalid plantation date format.")
            p_date = date.today()

        lat = lng = None
        if lat_str or lng_str:
            try:
                lat = float(lat_str)
                lng = float(lng_str)
                if not (-90 <= lat <= 90 and -180 <= lng <= 180):
                    errors.append("GPS coordinates must be valid latitude/longitude values.")
            except ValueError:
                errors.append("Latitude and Longitude must be numeric values.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return (
                render_template(
                    "saplings/register.html",
                    zones=zones,
                    drives=drives,
                    volunteers=volunteers,
                    suggested_code=suggested_code,
                    today=date.today().isoformat(),
                ),
                400,
            )

        photo_file = request.files.get("initial_photo")
        photo_rel_path = None
        if photo_file and photo_file.filename:
            photo_rel_path = save_uploaded_photo(
                photo_file, current_app.config["SAPLING_UPLOAD_FOLDER"], prefix=sapling_code
            )
            if photo_rel_path is None:
                flash("Unsupported photo format. Allowed: png, jpg, jpeg, webp, gif.", "warning")

        # Link volunteer automatically if user matches or chosen
        if not volunteer_id and g.current_user and g.current_user.volunteer_profile:
            volunteer_id = g.current_user.volunteer_profile.id

        sapling = Sapling(
            sapling_code=sapling_code,
            species_name=species_name,
            location_detail=location_detail,
            zone_id=zone_id,
            plantation_date=p_date,
            planter_name=planter_name,
            volunteer_id=volunteer_id,
            drive_id=drive_id if drive_id else None,
            initial_photo=photo_rel_path,
            latitude=lat,
            longitude=lng,
            watering_interval_days=max(1, watering_days),
        )
        target_url = url_for("saplings.sapling_details", sapling_code=sapling_code, _external=True)
        sapling.qr_code_path = generate_sapling_qr(
            sapling_code, target_url, current_app.config["QR_CODE_FOLDER"]
        )

        db.session.add(sapling)
        db.session.commit()
        sync_reminders([sapling])

        flash(f"Sapling {sapling.sapling_code} registered with QR code!", "success")
        return redirect(url_for("saplings.sapling_details", sapling_code=sapling.sapling_code))

    return render_template(
        "saplings/register.html",
        zones=zones,
        drives=drives,
        volunteers=volunteers,
        suggested_code=suggested_code,
        today=date.today().isoformat(),
    )


def _ensure_qr_file(sapling: Sapling) -> str:
    """Ensure the QR PNG file exists in QR_CODE_FOLDER and return its absolute path."""
    qr_folder = current_app.config["QR_CODE_FOLDER"]
    filename = os.path.basename(sapling.qr_code_path) if sapling.qr_code_path else ""
    abs_path = os.path.join(qr_folder, filename) if filename else ""
    if not filename or not os.path.exists(abs_path):
        target_url = url_for(
            "saplings.sapling_details", sapling_code=sapling.sapling_code, _external=True
        )
        sapling.qr_code_path = generate_sapling_qr(
            sapling.sapling_code, target_url, qr_folder
        )
        db.session.commit()
        abs_path = os.path.join(qr_folder, os.path.basename(sapling.qr_code_path))
    return abs_path


@saplings_bp.route("/<sapling_code>")
def sapling_details(sapling_code: str):
    """
    Page 7: Complete Sapling Details (publicly accessible so QR code scans open directly).
    Displays plantation metadata, QR label, latest condition, milestone progress, and full timeline.
    """
    sapling = Sapling.query.filter_by(sapling_code=sapling_code).first_or_404()
    _ensure_qr_file(sapling)
    return render_template("saplings/details.html", sapling=sapling)


@saplings_bp.route("/<sapling_code>/edit", methods=["GET", "POST"])
@login_required
def edit_sapling(sapling_code: str):
    """Edit existing sapling details without losing inspection history or QR identity."""
    sapling = Sapling.query.filter_by(sapling_code=sapling_code).first_or_404()
    zones = PlantationZone.query.order_by(PlantationZone.name.asc()).all()
    drives = PlantationDrive.query.order_by(PlantationDrive.drive_date.desc()).all()
    volunteers = Volunteer.query.all()

    if request.method == "POST":
        species_name = request.form.get("species_name", "").strip()
        location_detail = request.form.get("location_detail", "").strip()
        zone_id = request.form.get("zone_id", type=int)
        plantation_date_str = request.form.get("plantation_date", "").strip()
        planter_name = request.form.get("planter_name", "").strip()
        volunteer_id = request.form.get("volunteer_id", type=int)
        drive_id = request.form.get("drive_id", type=int)
        lat_str = request.form.get("latitude", "").strip()
        lng_str = request.form.get("longitude", "").strip()
        watering_days = request.form.get("watering_interval_days", 7, type=int) or 7

        if not species_name or not location_detail or not zone_id or not planter_name:
            flash("Species, location, zone, and planter name are required.", "danger")
            return render_template(
                "saplings/edit.html",
                sapling=sapling,
                zones=zones,
                drives=drives,
                volunteers=volunteers,
            ), 400

        try:
            sapling.plantation_date = (
                date.fromisoformat(plantation_date_str)
                if plantation_date_str
                else sapling.plantation_date
            )
        except ValueError:
            flash("Invalid plantation date.", "danger")
            return render_template(
                "saplings/edit.html",
                sapling=sapling,
                zones=zones,
                drives=drives,
                volunteers=volunteers,
            ), 400

        if lat_str and lng_str:
            try:
                sapling.latitude = float(lat_str)
                sapling.longitude = float(lng_str)
            except ValueError:
                flash("Coordinates must be valid numbers.", "danger")
                return render_template(
                    "saplings/edit.html",
                    sapling=sapling,
                    zones=zones,
                    drives=drives,
                    volunteers=volunteers,
                ), 400

        photo_file = request.files.get("initial_photo")
        if photo_file and photo_file.filename:
            rel_path = save_uploaded_photo(
                photo_file,
                current_app.config["SAPLING_UPLOAD_FOLDER"],
                prefix=sapling.sapling_code,
            )
            if rel_path:
                sapling.initial_photo = rel_path

        sapling.species_name = species_name
        sapling.location_detail = location_detail
        sapling.zone_id = zone_id
        sapling.planter_name = planter_name
        sapling.volunteer_id = volunteer_id if volunteer_id else None
        sapling.drive_id = drive_id if drive_id else None
        sapling.watering_interval_days = max(1, watering_days)
        sapling.updated_at = datetime.utcnow()

        db.session.commit()
        flash(f"Updated details for {sapling.sapling_code}.", "success")
        return redirect(url_for("saplings.sapling_details", sapling_code=sapling.sapling_code))

    return render_template(
        "saplings/edit.html",
        sapling=sapling,
        zones=zones,
        drives=drives,
        volunteers=volunteers,
    )


@saplings_bp.route("/<sapling_code>/adopt", methods=["POST"])
@login_required
def adopt_sapling(sapling_code: str):
    """Module 10: Allow a community member or volunteer to adopt a sapling."""
    sapling = Sapling.query.filter_by(sapling_code=sapling_code).first_or_404()
    adopter = request.form.get("adopted_by", "").strip() or g.current_user.full_name
    sapling.adopted_by = adopter
    sapling.adopted_at = date.today()
    db.session.commit()
    flash(f"{sapling.sapling_code} is now adopted by {adopter}!", "success")
    return redirect(url_for("saplings.sapling_details", sapling_code=sapling.sapling_code))


@saplings_bp.route("/qr-management")
@login_required
def qr_management():
    """Page 8: QR Code Management, Live Camera Scanner, and Manual Lookup."""
    q = request.args.get("q", "").strip()
    query = Sapling.query
    if q:
        query = query.filter(
            (Sapling.sapling_code.ilike(f"%{q}%")) | (Sapling.species_name.ilike(f"%{q}%"))
        )
    saplings = query.order_by(Sapling.plantation_date.desc(), Sapling.id.desc()).all()

    # Ensure all saplings have generated QR files
    for s in saplings:
        _ensure_qr_file(s)

    return render_template("saplings/qr_management.html", saplings=saplings, query_text=q)


@saplings_bp.route("/qr-print")
@login_required
def qr_print_sheet():
    """Printable QR code label cards for field tagging."""
    code = request.args.get("code", "").strip()
    if code:
        saplings = Sapling.query.filter_by(sapling_code=code).all()
    else:
        saplings = Sapling.query.order_by(Sapling.sapling_code.asc()).all()
    return render_template("saplings/qr_print.html", saplings=saplings)


@saplings_bp.route("/<sapling_code>/qr/download")
def download_qr(sapling_code: str):
    """Download unique QR code PNG for a specific sapling."""
    sapling = Sapling.query.filter_by(sapling_code=sapling_code).first_or_404()
    abs_path = _ensure_qr_file(sapling)
    return send_file(
        abs_path,
        mimetype="image/png",
        as_attachment=True,
        download_name=f"{sapling.sapling_code}_QR.png",
    )


@saplings_bp.route("/lookup", methods=["GET", "POST"])
def lookup_sapling():
    """Fallback manual Sapling ID lookup (and QR scan redirect target)."""
    code = (request.values.get("sapling_code", "") or "").strip().upper()
    if not code:
        flash("Enter a Sapling ID to look up.", "warning")
        return redirect(url_for("saplings.qr_management"))

    sapling = Sapling.query.filter(Sapling.sapling_code.ilike(code)).first()
    if not sapling:
        flash(f"No sapling found with ID '{code}'.", "danger")
        return redirect(url_for("saplings.qr_management", q=code))
    return redirect(url_for("saplings.sapling_details", sapling_code=sapling.sapling_code))
