from collections import defaultdict
from datetime import date, timedelta
import calendar
from flask import current_app
from models import (
    PlantationDrive,
    PlantationZone,
    Sapling,
    Volunteer,
)


def _compute_group_stats(saplings: list[Sapling]) -> dict:
    """
    Compute mandatory survival analytics for any list of saplings.
    Mandatory formula: Survival Rate (%) = (Alive Saplings / Total Saplings Planted) * 100.
    Uninspected saplings are included in total_planted and NEVER assumed alive.
    """
    total = len(saplings)
    alive = 0
    needs_attention = 0
    dead = 0
    uninspected = 0

    for s in saplings:
        cond = s.current_condition
        if cond == "Alive":
            alive += 1
        elif cond == "Needs Attention":
            needs_attention += 1
        elif cond == "Dead":
            dead += 1
        else:
            uninspected += 1

    inspected = alive + needs_attention + dead
    survival_rate = round((alive / total) * 100, 1) if total > 0 else 0.0
    inspection_coverage = round((inspected / total) * 100, 1) if total > 0 else 0.0

    return {
        "total_planted": total,
        "alive": alive,
        "needs_attention": needs_attention,
        "dead": dead,
        "uninspected": uninspected,
        "inspected": inspected,
        "survival_rate": survival_rate,
        "inspection_coverage": inspection_coverage,
    }


def _month_end(year: int, month: int) -> date:
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, last_day)


def get_full_analytics(saplings: list[Sapling] | None = None) -> dict:
    """Compute complete database-driven dashboard & survival analytics metrics."""
    if saplings is None:
        saplings = Sapling.query.order_by(Sapling.plantation_date.asc()).all()

    overall = _compute_group_stats(saplings)
    total_zones = PlantationZone.query.count()
    total_volunteers = Volunteer.query.count()
    total_drives = PlantationDrive.query.count()

    # Species-wise survival breakdown
    by_species_map: dict[str, list[Sapling]] = defaultdict(list)
    for s in saplings:
        by_species_map[s.species_name].append(s)

    species_stats = []
    for species, items in sorted(by_species_map.items(), key=lambda x: (-len(x[1]), x[0])):
        stats = _compute_group_stats(items)
        stats["species_name"] = species
        species_stats.append(stats)

    # Zone-wise survival breakdown
    zones = PlantationZone.query.order_by(PlantationZone.name.asc()).all()
    by_zone_map: dict[int, list[Sapling]] = defaultdict(list)
    for s in saplings:
        by_zone_map[s.zone_id].append(s)

    zone_stats = []
    for z in zones:
        items = by_zone_map.get(z.id, [])
        stats = _compute_group_stats(items)
        stats["zone_id"] = z.id
        stats["zone_name"] = z.name
        stats["zone_code"] = z.code
        stats["target_saplings"] = z.target_saplings
        zone_stats.append(stats)

    # Monthly plantation statistics (ordered chronologically)
    monthly_counts: dict[str, int] = defaultdict(int)
    for s in saplings:
        key = s.plantation_date.strftime("%Y-%m")
        monthly_counts[key] += 1

    sorted_months = sorted(monthly_counts.keys())
    monthly_plantation = [
        {
            "month": m,
            "label": date(int(m[:4]), int(m[5:7]), 1).strftime("%b %Y"),
            "planted": monthly_counts[m],
        }
        for m in sorted_months
    ]

    # Historical survival trends (cumulative survival rate at each month-end where data exists)
    all_months_set = set(sorted_months)
    for s in saplings:
        for rec in s.inspections:
            all_months_set.add(rec.inspection_date.strftime("%Y-%m"))
    if not all_months_set and saplings:
        all_months_set.add(date.today().strftime("%Y-%m"))

    trend_months = sorted(all_months_set)[-12:]
    historical_trends = []
    today = date.today()

    for m in trend_months:
        yr, mo = int(m[:4]), int(m[5:7])
        cutoff = min(_month_end(yr, mo), today)
        planted_as_of = [s for s in saplings if s.plantation_date <= cutoff]
        total_as_of = len(planted_as_of)
        alive_as_of = 0
        inspected_as_of = 0
        for s in planted_as_of:
            past_insps = [r for r in s.inspections if r.inspection_date <= cutoff]
            if past_insps:
                # s.inspections is already sorted descending by inspection_date, id
                latest_then = past_insps[0]
                inspected_as_of += 1
                if latest_then.condition == "Alive":
                    alive_as_of += 1
        rate_then = round((alive_as_of / total_as_of) * 100, 1) if total_as_of > 0 else 0.0
        cov_then = round((inspected_as_of / total_as_of) * 100, 1) if total_as_of > 0 else 0.0
        historical_trends.append(
            {
                "month": m,
                "label": date(yr, mo, 1).strftime("%b %Y"),
                "total_planted": total_as_of,
                "alive": alive_as_of,
                "survival_rate": rate_then,
                "inspection_coverage": cov_then,
            }
        )

    # Milestone inspection progress (7, 30, 60, 90 days)
    milestone_progress = []
    for day in (7, 30, 60, 90):
        eligible = 0
        completed = 0
        overdue = 0
        due_now = 0
        for s in saplings:
            if s.days_since_plantation >= day - 2:
                eligible += 1
                m_entry = next(m for m in s.milestone_progress if m["day"] == day)
                if m_entry["status"] == "Completed":
                    completed += 1
                elif m_entry["status"] == "Overdue":
                    overdue += 1
                elif m_entry["status"] == "Due Now":
                    due_now += 1
        pct = round((completed / eligible) * 100, 1) if eligible > 0 else 0.0
        milestone_progress.append(
            {
                "day": day,
                "label": f"Day {day}",
                "eligible": eligible,
                "completed": completed,
                "overdue": overdue,
                "due_now": due_now,
                "completion_rate": pct,
            }
        )

    # Environmental impact estimates (explicitly marked as estimates)
    co2_factor = current_app.config.get("ESTIMATED_CO2_KG_PER_SAPLING_YEAR", 10.5)
    o2_factor = current_app.config.get("ESTIMATED_O2_KG_PER_SAPLING_YEAR", 7.6)
    estimated_co2_kg = round(overall["alive"] * co2_factor, 1)
    estimated_o2_kg = round(overall["alive"] * o2_factor, 1)

    return {
        "overall": overall,
        "total_zones": total_zones,
        "total_volunteers": total_volunteers,
        "total_drives": total_drives,
        "species_stats": species_stats,
        "zone_stats": zone_stats,
        "monthly_plantation": monthly_plantation,
        "historical_trends": historical_trends,
        "milestone_progress": milestone_progress,
        "environmental_estimates": {
            "is_estimate": True,
            "alive_basis": overall["alive"],
            "co2_kg_per_year": estimated_co2_kg,
            "o2_kg_per_year": estimated_o2_kg,
            "co2_factor": co2_factor,
            "o2_factor": o2_factor,
        },
    }
