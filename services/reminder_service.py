from datetime import date, datetime, timedelta
from extensions import db
from models import Notification, Sapling


def sync_reminders(saplings: list[Sapling] | None = None) -> int:
    """
    Reliably evaluate all saplings and persist due/overdue/watering/attention
    reminders into the notifications table without duplicating existing keys.
    Returns count of newly created notifications.
    """
    if saplings is None:
        saplings = Sapling.query.all()

    today = date.today()
    created = 0

    existing_keys = {
        row[0]
        for row in db.session.query(Notification.unique_key)
        .filter(Notification.unique_key.isnot(None))
        .all()
    }

    def _add_if_new(
        unique_key: str,
        sapling: Sapling,
        category: str,
        priority: str,
        title: str,
        message: str,
        due_date: date | None,
    ) -> None:
        nonlocal created
        if unique_key in existing_keys:
            return
        notif = Notification(
            user_id=sapling.volunteer.user_id if sapling.volunteer else None,
            sapling_id=sapling.id,
            category=category,
            priority=priority,
            title=title,
            message=message,
            due_date=due_date,
            unique_key=unique_key,
            is_read=False,
        )
        db.session.add(notif)
        existing_keys.add(unique_key)
        created += 1

    for s in saplings:
        cond = s.current_condition
        latest = s.latest_inspection

        if cond == "Dead" and not s.is_replaced:
            _add_if_new(
                unique_key=f"dead:{s.id}:{latest.id if latest else 0}",
                sapling=s,
                category="attention_required",
                priority="High",
                title=f"Replacement Needed: {s.sapling_code} ({s.species_name})",
                message=(
                    f"Sapling {s.sapling_code} in {s.zone.name} was marked Dead on "
                    f"{latest.inspection_date if latest else today}. Schedule replacement."
                ),
                due_date=today,
            )
            continue

        if cond == "Needs Attention":
            _add_if_new(
                unique_key=f"attention:{s.id}:{latest.id if latest else 0}",
                sapling=s,
                category="attention_required",
                priority="High",
                title=f"Attention Required: {s.sapling_code} ({s.species_name})",
                message=(
                    f"{s.sapling_code} needs care: "
                    f"{(latest.action_required or latest.notes or 'Inspect condition')}."
                ),
                due_date=today,
            )

        if cond != "Dead":
            for m in s.milestone_progress:
                target_date = s.plantation_date + timedelta(days=m["day"])
                if m["status"] == "Due Now":
                    _add_if_new(
                        unique_key=f"milestone_due:{s.id}:d{m['day']}",
                        sapling=s,
                        category="inspection_due",
                        priority="Medium",
                        title=f"Day {m['day']} Inspection Due: {s.sapling_code}",
                        message=(
                            f"Sapling {s.sapling_code} ({s.species_name}) planted on "
                            f"{s.plantation_date} is due for its Day {m['day']} monitoring check."
                        ),
                        due_date=target_date,
                    )
                elif m["status"] == "Overdue":
                    _add_if_new(
                        unique_key=f"milestone_overdue:{s.id}:d{m['day']}",
                        sapling=s,
                        category="overdue",
                        priority="High",
                        title=f"Overdue Day {m['day']} Inspection: {s.sapling_code}",
                        message=(
                            f"Day {m['day']} check for {s.sapling_code} ({s.species_name}, "
                            f"{s.zone.name}) was due on {target_date}."
                        ),
                        due_date=target_date,
                    )

            # Watering reminder check
            last_water_date = s.plantation_date
            if latest and latest.watering_done:
                last_water_date = latest.inspection_date
            next_water_date = last_water_date + timedelta(days=s.watering_interval_days)
            if today >= next_water_date:
                # Bucket by week so new watering reminders can recur cleanly each cycle
                cycle_bucket = next_water_date.strftime("%Y-%m-%d")
                _add_if_new(
                    unique_key=f"watering:{s.id}:{cycle_bucket}",
                    sapling=s,
                    category="watering",
                    priority="Medium",
                    title=f"Watering Reminder: {s.sapling_code} ({s.species_name})",
                    message=(
                        f"{s.sapling_code} in {s.zone.name} is due for watering "
                        f"(last activity: {last_water_date}, interval: {s.watering_interval_days} days)."
                    ),
                    due_date=next_water_date,
                )

    if created > 0:
        db.session.commit()
    return created


def get_upcoming_schedule(horizon_days: int = 14) -> list[dict]:
    """Build upcoming monitoring & watering schedule for living/uninspected saplings."""
    today = date.today()
    limit = today + timedelta(days=horizon_days)
    saplings = Sapling.query.order_by(Sapling.plantation_date.asc()).all()
    schedule = []

    for s in saplings:
        if s.current_condition == "Dead":
            continue

        # Next milestone inspection
        for m in s.milestone_progress:
            if m["status"] in ("Overdue", "Due Now", "Upcoming"):
                due = s.plantation_date + timedelta(days=m["day"])
                if due <= limit:
                    schedule.append(
                        {
                            "sapling": s,
                            "task": f"Day {m['day']} Milestone Inspection",
                            "category": "Overdue" if m["status"] == "Overdue" else "Inspection",
                            "due_date": due,
                            "status": m["status"],
                        }
                    )
                break

        # Next watering
        latest = s.latest_inspection
        last_water = latest.inspection_date if (latest and latest.watering_done) else s.plantation_date
        water_due = last_water + timedelta(days=s.watering_interval_days)
        if water_due <= limit:
            schedule.append(
                {
                    "sapling": s,
                    "task": f"Scheduled Watering ({s.watering_interval_days}-day cycle)",
                    "category": "Watering",
                    "due_date": water_due,
                    "status": "Overdue" if water_due < today else ("Due Now" if water_due == today else "Upcoming"),
                }
            )

    schedule.sort(key=lambda x: x["due_date"])
    return schedule


def mark_notification_read(notification_id: int) -> bool:
    notif = Notification.query.get(notification_id)
    if not notif:
        return False
    notif.is_read = True
    notif.read_at = datetime.utcnow()
    db.session.commit()
    return True


def mark_all_notifications_read() -> int:
    unread = Notification.query.filter_by(is_read=False).all()
    now = datetime.utcnow()
    for n in unread:
        n.is_read = True
        n.read_at = now
    db.session.commit()
    return len(unread)
