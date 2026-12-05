import os
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


class Config:
    """Application configuration for the Community Tree Plantation Monitoring System."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "greenwatch-dev-secret-key-2026")
    INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{os.path.join(INSTANCE_DIR, 'tree_plantation.db')}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    MAX_CONTENT_LENGTH = 8 * 1024 * 1024  # 8 MB upload cap
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
    SAPLING_UPLOAD_FOLDER = os.path.join(UPLOAD_FOLDER, "saplings")
    INSPECTION_UPLOAD_FOLDER = os.path.join(UPLOAD_FOLDER, "inspections")
    QR_CODE_FOLDER = os.path.join(BASE_DIR, "static", "qrcodes")
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}

    ITEMS_PER_PAGE = 12
    AUTO_SEED_SAMPLE_DATA = os.environ.get("AUTO_SEED_SAMPLE_DATA", "true").lower() == "true"

    # Monitoring milestones in days after plantation
    INSPECTION_MILESTONES = [7, 30, 60, 90]
    OVERDUE_PERIODIC_DAYS = 30
    DEFAULT_WATERING_INTERVAL_DAYS = 7

    # Environmental impact estimation constants (clearly labeled as estimates in UI)
    ESTIMATED_CO2_KG_PER_SAPLING_YEAR = 10.5
    ESTIMATED_O2_KG_PER_SAPLING_YEAR = 7.6


class TestConfig(Config):
    """Configuration used during automated pytest execution."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    AUTO_SEED_SAMPLE_DATA = False
    WTF_CSRF_ENABLED = False
