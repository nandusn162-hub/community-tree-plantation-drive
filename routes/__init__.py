from flask import g, session
from models import Notification, User


def register_blueprints(app):
    """Register all application blueprints and global template context processors."""
    from routes.auth import auth_bp
    from routes.main import main_bp
    from routes.saplings import saplings_bp
    from routes.inspections import inspections_bp
    from routes.analytics import analytics_bp
    from routes.alerts import alerts_bp
    from routes.volunteers import volunteers_bp
    from routes.drives import drives_bp
    from routes.notifications import notifications_bp
    from routes.reports import reports_bp
    from routes.admin import admin_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(saplings_bp, url_prefix="/saplings")
    app.register_blueprint(inspections_bp, url_prefix="/inspections")
    app.register_blueprint(analytics_bp, url_prefix="/analytics")
    app.register_blueprint(alerts_bp, url_prefix="/alerts")
    app.register_blueprint(volunteers_bp, url_prefix="/volunteers")
    app.register_blueprint(drives_bp, url_prefix="/drives")
    app.register_blueprint(notifications_bp, url_prefix="/notifications")
    app.register_blueprint(reports_bp, url_prefix="/reports")
    app.register_blueprint(admin_bp, url_prefix="/admin")

    @app.before_request
    def load_logged_in_user():
        user_id = session.get("user_id")
        if user_id is None:
            g.current_user = None
        else:
            g.current_user = User.query.get(user_id)
            if g.current_user and not g.current_user.is_active:
                session.clear()
                g.current_user = None

    @app.context_processor
    def inject_global_context():
        unread_count = 0
        if g.get("current_user") is not None:
            unread_count = Notification.query.filter_by(is_read=False).count()
        return {
            "current_user": g.get("current_user"),
            "unread_notifications_count": unread_count,
        }
