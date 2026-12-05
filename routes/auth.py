from datetime import date
from functools import wraps
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from extensions import db
from models import User, Volunteer

auth_bp = Blueprint("auth", __name__)


def login_required(view):
    """Require an authenticated user for protected routes."""

    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.get("current_user") is None:
            flash("Please sign in to access this page.", "warning")
            return redirect(url_for("auth.login", next=request.full_path))
        return view(*args, **kwargs)

    return wrapped_view


def admin_required(view):
    """Require an authenticated administrator account."""

    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.get("current_user") is None:
            flash("Please sign in as an administrator.", "warning")
            return redirect(url_for("auth.login", next=request.full_path))
        if not g.current_user.is_admin:
            flash("Administrator access is required for that section.", "danger")
            return redirect(url_for("main.dashboard"))
        return view(*args, **kwargs)

    return wrapped_view


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if g.get("current_user") is not None:
        return redirect(url_for("main.dashboard"))

    active_tab = request.args.get("tab", "login")
    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter(
            (User.email == identifier.lower()) | (User.username == identifier)
        ).first()

        if user is None or not user.check_password(password):
            flash("Invalid username/email or password.", "danger")
            return render_template("auth/auth.html", active_tab="login"), 401

        if not user.is_active:
            flash("Your account has been deactivated. Contact an administrator.", "danger")
            return render_template("auth/auth.html", active_tab="login"), 403

        session.clear()
        session["user_id"] = user.id
        session["role"] = user.role
        flash(f"Welcome back, {user.full_name}!", "success")

        next_url = request.args.get("next") or request.form.get("next")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("main.dashboard"))

    return render_template("auth/auth.html", active_tab=active_tab)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if g.get("current_user") is not None:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip().lower()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        phone = request.form.get("phone", "").strip()
        department = request.form.get("department", "").strip() or "Community Volunteer"

        errors = []
        if not full_name or len(full_name) < 2:
            errors.append("Full name must be at least 2 characters.")
        if not username or len(username) < 3 or " " in username:
            errors.append("Username must be at least 3 characters without spaces.")
        if not email or "@" not in email:
            errors.append("A valid email address is required.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")
        if password != confirm_password:
            errors.append("Passwords do not match.")
        if User.query.filter_by(username=username).first():
            errors.append("That username is already taken.")
        if User.query.filter_by(email=email).first():
            errors.append("An account with that email already exists.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template("auth/auth.html", active_tab="register"), 400

        user = User(
            username=username,
            email=email,
            full_name=full_name,
            role="volunteer",
            is_active=True,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        volunteer = Volunteer(
            user_id=user.id,
            phone=phone,
            department=department,
            bio="Community tree plantation volunteer.",
            joined_at=date.today(),
        )
        db.session.add(volunteer)
        db.session.commit()

        session.clear()
        session["user_id"] = user.id
        session["role"] = user.role
        flash("Volunteer account created! Welcome to GreenWatch.", "success")
        return redirect(url_for("main.dashboard"))

    return render_template("auth/auth.html", active_tab="register")


@auth_bp.route("/logout", methods=["POST", "GET"])
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("main.home"))
