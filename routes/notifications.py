from flask import Blueprint, flash, redirect, render_template, request, url_for
from models import Notification
from routes.auth import login_required
from services.reminder_service import (
    get_upcoming_schedule,
    mark_all_notifications_read,
    mark_notification_read,
    sync_reminders,
)

notifications_bp = Blueprint("notifications", __name__)


@notifications_bp.route("/")
@login_required
def notification_center():
    """Page 16: Reminders, Upcoming 7/30/60/90 Monitoring Schedule & Notification History."""
    sync_reminders()
    category = request.args.get("category", "").strip()
    read_filter = request.args.get("status", "").strip()

    query = Notification.query
    if category:
        query = query.filter(Notification.category == category)
    if read_filter == "unread":
        query = query.filter(Notification.is_read.is_(False))
    elif read_filter == "read":
        query = query.filter(Notification.is_read.is_(True))

    notifications = query.order_by(
        Notification.is_read.asc(), Notification.created_at.desc()
    ).all()
    schedule = get_upcoming_schedule(horizon_days=14)
    unread_count = Notification.query.filter_by(is_read=False).count()

    return render_template(
        "notifications.html",
        notifications=notifications,
        schedule=schedule,
        unread_count=unread_count,
        filters={"category": category, "status": read_filter},
    )


@notifications_bp.route("/<int:notif_id>/read", methods=["POST"])
@login_required
def mark_read(notif_id: int):
    if mark_notification_read(notif_id):
        flash("Notification marked as read.", "success")
    return redirect(url_for("notifications.notification_center"))


@notifications_bp.route("/mark-all-read", methods=["POST"])
@login_required
def mark_all_read():
    count = mark_all_notifications_read()
    flash(f"Marked {count} notification(s) as read.", "info")
    return redirect(url_for("notifications.notification_center"))


@notifications_bp.route("/sync", methods=["POST"])
@login_required
def sync_now():
    created = sync_reminders()
    flash(
        f"Reminder check completed. {created} new reminder(s) generated."
        if created
        else "All reminders are already up to date.",
        "success",
    )
    return redirect(url_for("notifications.notification_center"))
