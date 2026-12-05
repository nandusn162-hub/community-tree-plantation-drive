from flask import Blueprint, render_template
from models import InspectionRecord, Notification, PlantationDrive, Sapling
from routes.auth import login_required
from services.alert_service import evaluate_sapling_alerts
from services.analytics_service import get_full_analytics
from services.reminder_service import sync_reminders

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def home():
    """Page 1: Landing page with nature hero, methodology, and live public stats."""
    analytics = get_full_analytics()
    recent_drives = (
        PlantationDrive.query.order_by(PlantationDrive.drive_date.desc()).limit(3).all()
    )
    recent_saplings = (
        Sapling.query.order_by(Sapling.plantation_date.desc(), Sapling.id.desc())
        .limit(4)
        .all()
    )
    return render_template(
        "home.html",
        analytics=analytics,
        recent_drives=recent_drives,
        recent_saplings=recent_saplings,
    )


@main_bp.route("/dashboard")
@login_required
def dashboard():
    """Page 4: Main Analytics Dashboard powered entirely by SQLite database records."""
    sync_reminders()
    analytics = get_full_analytics()
    alert_summary = evaluate_sapling_alerts(include_resolved=False)
    recent_inspections = (
        InspectionRecord.query.join(Sapling)
        .order_by(InspectionRecord.inspection_date.desc(), InspectionRecord.id.desc())
        .limit(6)
        .all()
    )
    recent_notifications = (
        Notification.query.order_by(Notification.is_read.asc(), Notification.created_at.desc())
        .limit(5)
        .all()
    )
    return render_template(
        "dashboard.html",
        analytics=analytics,
        alert_summary=alert_summary,
        recent_inspections=recent_inspections,
        recent_notifications=recent_notifications,
    )
