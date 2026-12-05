from datetime import date
from flask import Blueprint, Response, render_template
from routes.auth import login_required
from services.alert_service import evaluate_sapling_alerts
from services.analytics_service import get_full_analytics
from services.report_service import generate_csv_report

reports_bp = Blueprint("reports", __name__)


@reports_bp.route("/")
@login_required
def reports_hub():
    """Page 17: Reports and CSV Export Hub."""
    analytics = get_full_analytics()
    return render_template("reports/index.html", analytics=analytics)


@reports_bp.route("/export/<report_type>")
@login_required
def export_csv(report_type: str):
    """Download one of the 7 database-driven CSV reports."""
    allowed_types = {
        "plantation_register",
        "inspection_history",
        "survival_analysis",
        "species_report",
        "zone_report",
        "attention_overdue",
        "volunteer_summary",
    }
    if report_type not in allowed_types:
        report_type = "plantation_register"

    filename, csv_content = generate_csv_report(report_type)
    return Response(
        csv_content,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@reports_bp.route("/summary-print")
@login_required
def summary_print():
    """Printable Project Summary Report."""
    analytics = get_full_analytics()
    alert_data = evaluate_sapling_alerts(include_resolved=False)
    return render_template(
        "reports/summary_print.html",
        analytics=analytics,
        alert_data=alert_data,
        generated_date=date.today(),
    )
