import csv
import io
from models import InspectionRecord, Sapling, Volunteer
from services.alert_service import evaluate_sapling_alerts
from services.analytics_service import get_full_analytics


def _to_csv_string(headers: list[str], rows: list[list]) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)
    writer.writerows(rows)
    return output.getvalue()


def generate_csv_report(report_type: str) -> tuple[str, str]:
    """
    Generate downloadable CSV content and filename for all required report types.
    Returns (filename, csv_text).
    """
    if report_type == "plantation_register":
        saplings = Sapling.query.order_by(Sapling.plantation_date.desc(), Sapling.id.desc()).all()
        headers = [
            "Sapling ID",
            "Species",
            "Zone",
            "Location Detail",
            "Plantation Date",
            "Planter / Volunteer",
            "Drive",
            "Latitude",
            "Longitude",
            "Current Condition",
            "Total Inspections",
            "Latest Inspection Date",
            "Adopted By",
        ]
        rows = []
        for s in saplings:
            latest = s.latest_inspection
            rows.append(
                [
                    s.sapling_code,
                    s.species_name,
                    s.zone.name if s.zone else "",
                    s.location_detail,
                    s.plantation_date.isoformat(),
                    s.planter_name,
                    s.drive.title if s.drive else "Independent",
                    s.latitude if s.latitude is not None else "",
                    s.longitude if s.longitude is not None else "",
                    s.current_condition,
                    len(s.inspections),
                    latest.inspection_date.isoformat() if latest else "Never Inspected",
                    s.adopted_by or "",
                ]
            )
        return "plantation_register_report.csv", _to_csv_string(headers, rows)

    if report_type == "inspection_history":
        records = (
            InspectionRecord.query.join(Sapling)
            .order_by(InspectionRecord.inspection_date.desc(), InspectionRecord.id.desc())
            .all()
        )
        headers = [
            "Inspection ID",
            "Sapling ID",
            "Species",
            "Zone",
            "Inspection Date",
            "Milestone",
            "Condition",
            "Inspector Name",
            "Height (cm)",
            "Watering Done",
            "Watering / Maintenance Details",
            "Action Required",
            "Notes",
        ]
        rows = [
            [
                r.id,
                r.sapling.sapling_code,
                r.sapling.species_name,
                r.sapling.zone.name if r.sapling.zone else "",
                r.inspection_date.isoformat(),
                r.milestone_tag,
                r.condition,
                r.inspector_name,
                r.height_cm if r.height_cm is not None else "",
                "Yes" if r.watering_done else "No",
                r.watering_details,
                r.action_required,
                r.notes,
            ]
            for r in records
        ]
        return "inspection_history_report.csv", _to_csv_string(headers, rows)

    if report_type == "survival_analysis":
        analytics = get_full_analytics()
        ov = analytics["overall"]
        est = analytics["environmental_estimates"]
        headers = ["Metric", "Value", "Notes"]
        rows = [
            ["Total Saplings Planted", ov["total_planted"], "All registered saplings"],
            ["Alive Saplings", ov["alive"], "Based on latest inspection record"],
            ["Needs Attention Saplings", ov["needs_attention"], "Based on latest inspection record"],
            ["Dead Saplings", ov["dead"], "Based on latest inspection record"],
            ["Uninspected (Pending Verification)", ov["uninspected"], "Never assumed alive"],
            ["Overall Survival Rate (%)", ov["survival_rate"], "Formula: (Alive / Total Planted) * 100"],
            ["Inspection Coverage (%)", ov["inspection_coverage"], "(Inspected / Total Planted) * 100"],
            ["Total Plantation Zones", analytics["total_zones"], "Active registered zones"],
            ["Total Volunteers", analytics["total_volunteers"], "Registered community volunteers"],
            ["Estimated Annual CO2 Sequestration (kg/year)", est["co2_kg_per_year"], "Estimate based on alive saplings"],
            ["Estimated Annual O2 Output (kg/year)", est["o2_kg_per_year"], "Estimate based on alive saplings"],
        ]
        return "survival_analysis_report.csv", _to_csv_string(headers, rows)

    if report_type == "species_report":
        analytics = get_full_analytics()
        headers = [
            "Species",
            "Total Planted",
            "Alive",
            "Needs Attention",
            "Dead",
            "Uninspected",
            "Survival Rate (%)",
            "Inspection Coverage (%)",
        ]
        rows = [
            [
                sp["species_name"],
                sp["total_planted"],
                sp["alive"],
                sp["needs_attention"],
                sp["dead"],
                sp["uninspected"],
                sp["survival_rate"],
                sp["inspection_coverage"],
            ]
            for sp in analytics["species_stats"]
        ]
        return "species_wise_report.csv", _to_csv_string(headers, rows)

    if report_type == "zone_report":
        analytics = get_full_analytics()
        headers = [
            "Zone Code",
            "Zone Name",
            "Target Saplings",
            "Total Planted",
            "Alive",
            "Needs Attention",
            "Dead",
            "Uninspected",
            "Survival Rate (%)",
            "Inspection Coverage (%)",
        ]
        rows = [
            [
                z["zone_code"],
                z["zone_name"],
                z["target_saplings"],
                z["total_planted"],
                z["alive"],
                z["needs_attention"],
                z["dead"],
                z["uninspected"],
                z["survival_rate"],
                z["inspection_coverage"],
            ]
            for z in analytics["zone_stats"]
        ]
        return "zone_wise_report.csv", _to_csv_string(headers, rows)

    if report_type == "attention_overdue":
        alert_data = evaluate_sapling_alerts(include_resolved=True)
        headers = [
            "Sapling ID",
            "Species",
            "Zone",
            "Current Condition",
            "Alert Category",
            "Priority",
            "Status",
            "Reasons",
            "Latest Care Action",
        ]
        rows = [
            [
                a["sapling"].sapling_code,
                a["sapling"].species_name,
                a["sapling"].zone.name if a["sapling"].zone else "",
                a["sapling"].current_condition,
                a["category"],
                a["priority"],
                "Resolved" if a["is_resolved"] else "Open",
                " | ".join(a["reasons"]),
                a["latest_care"].action_taken if a["latest_care"] else "None",
            ]
            for a in alert_data["alerts"]
        ]
        return "attention_and_overdue_report.csv", _to_csv_string(headers, rows)

    # Default / volunteer_summary
    volunteers = Volunteer.query.all()
    headers = [
        "Volunteer Name",
        "Email",
        "Department / Community",
        "Joined Date",
        "Saplings Planted",
        "Drives Participated",
    ]
    rows = [
        [
            v.display_name,
            v.user.email if v.user else "",
            v.department,
            v.joined_at.isoformat(),
            len(v.saplings),
            len(v.drive_participations),
        ]
        for v in volunteers
    ]
    return "volunteer_contribution_report.csv", _to_csv_string(headers, rows)
