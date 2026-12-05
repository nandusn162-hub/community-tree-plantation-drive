import os
from flask import Flask, render_template
from config import Config
from extensions import db
from routes import register_blueprints
from services.seed_service import seed_sample_data


def create_app(config_class=Config) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Ensure required local directories exist automatically
    for folder in (
        app.config["INSTANCE_DIR"],
        app.config["SAPLING_UPLOAD_FOLDER"],
        app.config["INSPECTION_UPLOAD_FOLDER"],
        app.config["QR_CODE_FOLDER"],
    ):
        os.makedirs(folder, exist_ok=True)

    db.init_app(app)
    register_blueprints(app)

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/error.html", code=404, title="Page Not Found", message="The requested sapling or page could not be located."), 404

    @app.errorhandler(500)
    def server_error(error):
        return render_template("errors/error.html", code=500, title="Internal Server Error", message="An unexpected error occurred while processing your request."), 500

    with app.app_context():
        db.create_all()
        if app.config.get("AUTO_SEED_SAMPLE_DATA", True):
            seed_sample_data(force_reset=False)

    @app.cli.command("init-db")
    def init_db_command():
        """Initialize SQLite tables and load sample data if empty."""
        db.create_all()
        seeded = seed_sample_data(force_reset=False)
        print("Database initialized." + (" Sample data loaded." if seeded else " Existing data preserved."))

    @app.cli.command("reset-sample-data")
    def reset_sample_command():
        """Reset database and reload sample plantation dataset."""
        db.create_all()
        seed_sample_data(force_reset=True)
        print("Database reset and sample data reloaded.")

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
