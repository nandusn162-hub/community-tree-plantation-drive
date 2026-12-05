from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from extensions import db
from models import Volunteer
from routes.auth import login_required

volunteers_bp = Blueprint("volunteers", __name__)


@volunteers_bp.route("/")
@login_required
def list_volunteers():
    """Page 14: Volunteer Management, Contribution Dashboard & Community Leaderboard."""
    search = request.args.get("q", "").strip().lower()
    dept = request.args.get("department", "").strip()

    all_volunteers = Volunteer.query.all()
    departments = sorted({v.department for v in all_volunteers if v.department})

    rows = []
    for v in all_volunteers:
        if search:
            haystack = f"{v.display_name} {v.user.email if v.user else ''} {v.department}".lower()
            if search not in haystack:
                continue
        if dept and v.department != dept:
            continue
        alive_count = sum(1 for s in v.saplings if s.current_condition == "Alive")
        total_planted = len(v.saplings)
        survival_pct = round((alive_count / total_planted) * 100, 1) if total_planted else 0.0
        inspections_logged = len(v.user.inspections) if v.user else 0
        rows.append(
            {
                "volunteer": v,
                "total_planted": total_planted,
                "alive_count": alive_count,
                "survival_pct": survival_pct,
                "drives_count": len(v.drive_participations),
                "inspections_logged": inspections_logged,
                "score": total_planted * 10 + len(v.drive_participations) * 15 + inspections_logged * 5,
            }
        )

    rows.sort(key=lambda r: (-r["total_planted"], -r["score"], r["volunteer"].display_name))

    return render_template(
        "volunteers/list.html",
        volunteer_rows=rows,
        departments=departments,
        filters={"q": request.args.get("q", ""), "department": dept},
    )


@volunteers_bp.route("/<int:volunteer_id>", methods=["GET", "POST"])
@login_required
def volunteer_profile(volunteer_id: int):
    """Volunteer profile, saplings planted, participation history & profile editing."""
    volunteer = Volunteer.query.get_or_404(volunteer_id)
    can_edit = g.current_user.is_admin or (
        g.current_user.volunteer_profile and g.current_user.volunteer_profile.id == volunteer.id
    )

    if request.method == "POST":
        if not can_edit:
            flash("You do not have permission to edit this profile.", "danger")
            return redirect(url_for("volunteers.volunteer_profile", volunteer_id=volunteer.id))

        volunteer.phone = request.form.get("phone", "").strip()
        volunteer.department = request.form.get("department", "").strip() or volunteer.department
        volunteer.bio = request.form.get("bio", "").strip()
        full_name = request.form.get("full_name", "").strip()
        if full_name and volunteer.user:
            volunteer.user.full_name = full_name
        db.session.commit()
        flash("Volunteer profile updated.", "success")
        return redirect(url_for("volunteers.volunteer_profile", volunteer_id=volunteer.id))

    alive_count = sum(1 for s in volunteer.saplings if s.current_condition == "Alive")
    total_planted = len(volunteer.saplings)
    survival_rate = round((alive_count / total_planted) * 100, 1) if total_planted else 0.0

    return render_template(
        "volunteers/profile.html",
        volunteer=volunteer,
        can_edit=can_edit,
        alive_count=alive_count,
        total_planted=total_planted,
        survival_rate=survival_rate,
    )


@volunteers_bp.route("/<int:volunteer_id>/certificate")
@login_required
def certificate(volunteer_id: int):
    """Module 10: Printable Digital Volunteer Participation Certificate."""
    volunteer = Volunteer.query.get_or_404(volunteer_id)
    total_planted = len(volunteer.saplings)
    alive_count = sum(1 for s in volunteer.saplings if s.current_condition == "Alive")
    return render_template(
        "volunteers/certificate.html",
        volunteer=volunteer,
        total_planted=total_planted,
        alive_count=alive_count,
    )
