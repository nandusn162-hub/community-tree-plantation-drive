from datetime import date, datetime
from flask import current_app
from extensions import db
from models import CareAction, ReplacementRecord, Sapling


def evaluate_sapling_alerts(
    zone_id: int | None = None,
    species: str | None = None,
    status_filter: str | None = None,
    include_resolved: bool = True,
) -> dict:
    """
    Automatically evaluate all saplings for attention alerts:
    - Dead saplings (not yet replaced -> Critical)
    - Needs Attention saplings (High)
    - Overdue inspections (missed 7/30/60/90 milestone or >30d since last inspection)
    - Missing required follow-up inspections (uninspected >= 7 days)
    - Watering / maintenance required
    """
    query = Sapling.query
    if zone_id:
        query = query.filter(Sapling.zone_id == zone_id)
    if species:
        query = query.filter(Sapling.species_name == species)

    saplings = query.order_by(Sapling.plantation_date.asc()).all()
    today = date.today()
    periodic_limit = current_app.config.get("OVERDUE_PERIODIC_DAYS", 30)

    alerts = []
    counts = {
        "total_open": 0,
        "total_resolved": 0,
        "critical": 0,
        "high": 0,
        "medium": 0,
        "dead": 0,
        "needs_attention": 0,
        "overdue": 0,
        "watering": 0,
    }

    for s in saplings:
        latest = s.latest_inspection
        cond = s.current_condition
        reasons = []
        primary_category = None
        priority = "Medium"

        # Determine if latest care action resolved the current alert window
        latest_care = s.care_actions[0] if s.care_actions else None
        resolved_after_inspection = False
        if latest_care and latest_care.status == "Resolved":
            if latest is None:
                resolved_after_inspection = (today - latest_care.action_date).days <= 7
            else:
                resolved_after_inspection = latest_care.action_date >= latest.inspection_date

        # 1. Dead sapling
        if cond == "Dead":
            if s.is_replaced:
                # Replaced dead sapling is considered resolved
                alerts.append(
                    {
                        "sapling": s,
                        "latest_inspection": latest,
                        "category": "Dead (Replaced)",
                        "priority": "Low",
                        "priority_rank": 4,
                        "reasons": ["Dead sapling has been replaced."],
                        "is_resolved": True,
                        "latest_care": latest_care,
                    }
                )
                counts["total_resolved"] += 1
                continue
            primary_category = "Dead"
            priority = "Critical"
            reasons.append("Latest inspection recorded condition as Dead — replacement required.")
            counts["dead"] += 1

        # 2. Needs Attention
        elif cond == "Needs Attention":
            primary_category = "Needs Attention"
            priority = "High"
            detail = latest.action_required or latest.notes or "Follow-up care needed."
            reasons.append(f"Marked 'Needs Attention' on {latest.inspection_date}: {detail}")
            counts["needs_attention"] += 1

        # 3. Overdue milestones / missing follow-up inspections (for non-dead saplings)
        if cond != "Dead":
            overdue_milestones = [
                m["label"] for m in s.milestone_progress if m["status"] == "Overdue"
            ]
            if latest is None and s.days_since_plantation >= 7:
                if not primary_category:
                    primary_category = "Missing Follow-Up"
                    priority = "High"
                reasons.append(
                    f"Uninspected for {s.days_since_plantation} days (Day 7 baseline overdue)."
                )
                counts["overdue"] += 1
            elif overdue_milestones:
                if not primary_category:
                    primary_category = "Overdue Inspection"
                    priority = "High" if len(overdue_milestones) > 1 else "Medium"
                reasons.append(
                    f"Overdue milestone inspection(s): {', '.join(overdue_milestones)}."
                )
                counts["overdue"] += 1
            elif latest is not None and (today - latest.inspection_date).days > periodic_limit:
                days_gap = (today - latest.inspection_date).days
                if not primary_category:
                    primary_category = "Overdue Inspection"
                    priority = "Medium"
                reasons.append(f"No periodic inspection in the last {days_gap} days.")
                counts["overdue"] += 1

            # 4. Watering or maintenance needed
            needs_water = False
            if latest is not None:
                days_since_last = (today - latest.inspection_date).days
                if not latest.watering_done or days_since_last >= s.watering_interval_days:
                    needs_water = True
                if latest.action_required and cond == "Alive":
                    reasons.append(f"Maintenance action noted: {latest.action_required}")
                    if not primary_category:
                        primary_category = "Watering / Maintenance"
                        priority = "Medium"
            elif s.days_since_plantation >= s.watering_interval_days:
                needs_water = True

            if needs_water:
                if not primary_category:
                    primary_category = "Watering / Maintenance"
                    priority = "Medium"
                reasons.append(
                    f"Watering due (schedule: every {s.watering_interval_days} days)."
                )
                counts["watering"] += 1

        if not reasons:
            continue

        is_resolved = resolved_after_inspection and cond != "Dead"
        if is_resolved:
            counts["total_resolved"] += 1
        else:
            counts["total_open"] += 1
            if priority == "Critical":
                counts["critical"] += 1
            elif priority == "High":
                counts["high"] += 1
            else:
                counts["medium"] += 1

        if not include_resolved and is_resolved:
            continue

        if status_filter and status_filter != "All":
            if status_filter == "Open" and is_resolved:
                continue
            elif status_filter == "Resolved" and not is_resolved:
                continue
            elif status_filter not in ("Open", "Resolved") and primary_category != status_filter:
                continue

        priority_rank = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}.get(priority, 3)
        alerts.append(
            {
                "sapling": s,
                "latest_inspection": latest,
                "category": primary_category,
                "priority": priority,
                "priority_rank": priority_rank,
                "reasons": reasons,
                "is_resolved": is_resolved,
                "latest_care": latest_care,
            }
        )

    alerts.sort(key=lambda item: (item["is_resolved"], item["priority_rank"], -item["sapling"].days_since_plantation))
    return {"alerts": alerts, "counts": counts}


def log_care_action(
    sapling: Sapling,
    alert_type: str,
    action_taken: str,
    performed_by: str,
    status: str = "Resolved",
    notes: str = "",
    action_date: date | None = None,
) -> CareAction:
    """Persist a care action in action history and optionally resolve the alert."""
    latest = sapling.latest_inspection
    care = CareAction(
        sapling_id=sapling.id,
        inspection_id=latest.id if latest else None,
        alert_type=alert_type,
        action_taken=action_taken,
        performed_by=performed_by,
        action_date=action_date or date.today(),
        status=status,
        resolved_at=datetime.utcnow() if status == "Resolved" else None,
        notes=notes,
    )
    db.session.add(care)
    db.session.commit()
    return care


def record_dead_replacement(
    original_sapling: Sapling,
    new_sapling: Sapling | None,
    reason: str,
    replaced_by: str,
    notes: str = "",
    replacement_date: date | None = None,
) -> ReplacementRecord:
    """Record replacement of a dead sapling and mark original sapling as replaced."""
    rep = ReplacementRecord(
        original_sapling_id=original_sapling.id,
        replacement_sapling_id=new_sapling.id if new_sapling else None,
        replacement_date=replacement_date or date.today(),
        reason=reason,
        replaced_by=replaced_by,
        notes=notes,
    )
    original_sapling.is_replaced = True
    care = CareAction(
        sapling_id=original_sapling.id,
        inspection_id=original_sapling.latest_inspection.id if original_sapling.latest_inspection else None,
        alert_type="Replacement",
        action_taken=(
            f"Replaced dead sapling with {new_sapling.sapling_code}"
            if new_sapling
            else "Recorded dead sapling replacement"
        ),
        performed_by=replaced_by,
        action_date=replacement_date or date.today(),
        status="Resolved",
        resolved_at=datetime.utcnow(),
        notes=notes or reason,
    )
    db.session.add(rep)
    db.session.add(care)
    db.session.commit()
    return rep
