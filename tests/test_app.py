from datetime import date, timedelta
import os
import tempfile
import pytest
from app import create_app
from config import TestConfig
from extensions import db
from models import (
    InspectionRecord,
    Notification,
    PlantationZone,
    Sapling,
    User,
    Volunteer,
)
from services.analytics_service import get_full_analytics
from services.seed_service import seed_sample_data


@pytest.fixture
def app():
    tmp_dir = tempfile.mkdtemp()

    class LocalTestConfig(TestConfig):
        SAPLING_UPLOAD_FOLDER = os.path.join(tmp_dir, "saplings")
        INSPECTION_UPLOAD_FOLDER = os.path.join(tmp_dir, "inspections")
        QR_CODE_FOLDER = os.path.join(tmp_dir, "qrcodes")

    test_app = create_app(LocalTestConfig)
    with test_app.app_context():
        db.create_all()
        seed_sample_data(force_reset=False)
        yield test_app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def login_as(client, identifier, password):
    return client.post(
        "/auth/login",
        data={"identifier": identifier, "password": password},
        follow_redirects=True,
    )


def test_public_pages_load(client):
    for path in ["/", "/analytics/map", "/drives/", "/auth/login", "/auth/register"]:
        resp = client.get(path)
        assert resp.status_code == 200, f"Failed on {path}"
    assert client.get("/about").status_code == 404


def test_protected_routes_require_login(client):
    for path in ["/dashboard", "/saplings/", "/inspections/", "/alerts/", "/reports/", "/admin/"]:
        resp = client.get(path)
        assert resp.status_code == 302
        assert "/auth/login" in resp.headers["Location"]


def test_role_protection_on_admin(client):
    login_as(client, "aarav@greenwatch.edu", "Volunteer@123")
    resp = client.get("/admin/", follow_redirects=False)
    assert resp.status_code == 302
    assert "/dashboard" in resp.headers["Location"]


def test_volunteer_registration_and_login(client, app):
    resp = client.post(
        "/auth/register",
        data={
            "full_name": "Test Volunteer",
            "username": "testvol",
            "email": "testvol@greenwatch.edu",
            "password": "Password123",
            "confirm_password": "Password123",
            "department": "Urban Forestry",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Plantation &amp; Survival Monitoring Dashboard" in resp.data
    with app.app_context():
        u = User.query.filter_by(username="testvol").first()
        assert u is not None
        assert u.role == "volunteer"
        assert u.volunteer_profile is not None


def test_sapling_registry_qr_and_edit(client, app):
    login_as(client, "aarav@greenwatch.edu", "Volunteer@123")
    with app.app_context():
        zone = PlantationZone.query.first()
        zone_id = zone.id

    resp = client.post(
        "/saplings/register",
        data={
            "sapling_code": "SAP-TEST-0100",
            "species_name": "Neem (Azadirachta indica)",
            "zone_id": zone_id,
            "location_detail": "Test Plot A",
            "plantation_date": date.today().isoformat(),
            "planter_name": "Aarav Sharma",
            "latitude": "28.6901",
            "longitude": "77.2101",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"SAP-TEST-0100" in resp.data
    assert b"Pending Verification (Uninspected)" in resp.data

    # QR PNG download works
    qr_resp = client.get("/saplings/SAP-TEST-0100/qr/download")
    assert qr_resp.status_code == 200
    assert qr_resp.mimetype == "image/png"

    # Edit sapling
    edit_resp = client.post(
        "/saplings/SAP-TEST-0100/edit",
        data={
            "species_name": "Peepal (Ficus religiosa)",
            "zone_id": zone_id,
            "location_detail": "Updated Plot B",
            "plantation_date": date.today().isoformat(),
            "planter_name": "Aarav Sharma",
        },
        follow_redirects=True,
    )
    assert edit_resp.status_code == 200
    assert b"Updated Plot B" in edit_resp.data


def test_append_only_inspections_and_survival_formula(client, app):
    with app.app_context():
        # Clear seeded saplings to test exact math cleanly
        db.session.query(InspectionRecord).delete()
        db.session.query(Sapling).delete()
        db.session.commit()

        zone = PlantationZone.query.first()
        today = date.today()
        s1 = Sapling(sapling_code="MATH-1", species_name="Neem", location_detail="P1", zone_id=zone.id, plantation_date=today - timedelta(days=20), planter_name="Tester")
        s2 = Sapling(sapling_code="MATH-2", species_name="Neem", location_detail="P2", zone_id=zone.id, plantation_date=today - timedelta(days=20), planter_name="Tester")
        s3 = Sapling(sapling_code="MATH-3", species_name="Neem", location_detail="P3", zone_id=zone.id, plantation_date=today - timedelta(days=20), planter_name="Tester")
        s4 = Sapling(sapling_code="MATH-4", species_name="Neem", location_detail="P4", zone_id=zone.id, plantation_date=today - timedelta(days=20), planter_name="Tester")
        db.session.add_all([s1, s2, s3, s4])
        db.session.commit()

    login_as(client, "aarav@greenwatch.edu", "Volunteer@123")

    with app.app_context():
        s1_id = Sapling.query.filter_by(sapling_code="MATH-1").first().id
        s2_id = Sapling.query.filter_by(sapling_code="MATH-2").first().id
        s3_id = Sapling.query.filter_by(sapling_code="MATH-3").first().id

    # Log 2 inspections on MATH-1: first Needs Attention, later Alive -> history length must be 2, latest = Alive
    client.post(
        "/inspections/add",
        data={"sapling_id": s1_id, "inspection_date": (date.today() - timedelta(days=10)).isoformat(), "condition": "Needs Attention", "inspector_name": "Aarav"},
    )
    client.post(
        "/inspections/add",
        data={"sapling_id": s1_id, "inspection_date": date.today().isoformat(), "condition": "Alive", "inspector_name": "Aarav"},
    )
    # MATH-2 = Dead
    client.post(
        "/inspections/add",
        data={"sapling_id": s2_id, "inspection_date": date.today().isoformat(), "condition": "Dead", "inspector_name": "Aarav"},
    )
    # MATH-3 = Needs Attention
    client.post(
        "/inspections/add",
        data={"sapling_id": s3_id, "inspection_date": date.today().isoformat(), "condition": "Needs Attention", "inspector_name": "Aarav"},
    )
    # MATH-4 = Uninspected (0 inspections)

    with app.app_context():
        m1 = Sapling.query.filter_by(sapling_code="MATH-1").first()
        assert len(m1.inspections) == 2  # Never deleted earlier record
        assert m1.current_condition == "Alive"

        analytics = get_full_analytics()
        ov = analytics["overall"]
        assert ov["total_planted"] == 4
        assert ov["alive"] == 1
        assert ov["dead"] == 1
        assert ov["needs_attention"] == 1
        assert ov["uninspected"] == 1
        # Mandatory formula: (1 / 4) * 100 = 25.0%
        assert ov["survival_rate"] == 25.0
        # Coverage: (3 / 4) * 100 = 75.0%
        assert ov["inspection_coverage"] == 75.0


def test_alerts_care_action_and_dead_replacement(client, app):
    login_as(client, "admin@greenwatch.edu", "Admin@123")
    with app.app_context():
        # SAP-2026-0012 is Dead and not yet replaced
        dead_sap = Sapling.query.filter_by(sapling_code="SAP-2026-0012").first()
        assert dead_sap is not None
        assert dead_sap.current_condition == "Dead"
        dead_id = dead_sap.id

        attn_sap = Sapling.query.filter_by(sapling_code="SAP-2026-0003").first()
        attn_id = attn_sap.id

    # Log care action
    resp1 = client.post(
        "/alerts/care-action",
        data={
            "sapling_id": attn_id,
            "alert_type": "Needs Attention",
            "action_taken": "Applied organic neem spray",
            "performed_by": "Dr. Meera Nair",
            "status": "Resolved",
        },
        follow_redirects=True,
    )
    assert resp1.status_code == 200
    assert b"Care action logged" in resp1.data

    # Replace dead sapling
    resp2 = client.post(
        "/alerts/replace-dead",
        data={
            "original_sapling_id": dead_id,
            "new_sapling_code": "SAP-2026-0999",
            "new_species_name": "Neem (Azadirachta indica)",
            "reason": "Heat stress mortality",
            "replaced_by": "Dr. Meera Nair",
        },
        follow_redirects=True,
    )
    assert resp2.status_code == 200
    assert b"SAP-2026-0999" in resp2.data

    with app.app_context():
        assert Sapling.query.filter_by(sapling_code="SAP-2026-0012").first().is_replaced is True
        assert Sapling.query.filter_by(sapling_code="SAP-2026-0999").first() is not None


def test_all_authenticated_pages_and_csv_exports(client, app):
    login_as(client, "admin@greenwatch.edu", "Admin@123")

    pages = [
        "/dashboard",
        "/saplings/",
        "/saplings/register",
        "/saplings/SAP-2026-0001",
        "/saplings/qr-management",
        "/saplings/qr-print",
        "/inspections/",
        "/inspections/add",
        "/analytics/",
        "/analytics/map",
        "/alerts/",
        "/volunteers/",
        "/drives/",
        "/notifications/",
        "/reports/",
        "/reports/summary-print",
        "/admin/",
    ]
    for path in pages:
        resp = client.get(path)
        assert resp.status_code == 200, f"Route failed: {path}"

    # Verify JSON APIs
    assert client.get("/analytics/api/data").status_code == 200
    map_json = client.get("/analytics/api/map-data").get_json()
    assert len(map_json["saplings"]) > 0
    assert len(map_json["zones"]) > 0

    # Verify all 7 CSV exports
    for r_type in [
        "plantation_register",
        "inspection_history",
        "survival_analysis",
        "species_report",
        "zone_report",
        "attention_overdue",
        "volunteer_summary",
    ]:
        csv_resp = client.get(f"/reports/export/{r_type}")
        assert csv_resp.status_code == 200
        assert "text/csv" in csv_resp.mimetype
        assert len(csv_resp.data) > 20

    # Verify notification mark-all-read
    notif_resp = client.post("/notifications/mark-all-read", follow_redirects=True)
    assert notif_resp.status_code == 200
    with app.app_context():
        assert Notification.query.filter_by(is_read=False).count() == 0
