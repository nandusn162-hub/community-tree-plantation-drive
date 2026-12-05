from datetime import date, timedelta
from flask import current_app
from extensions import db
from models import (
    CareAction,
    DriveParticipant,
    InspectionRecord,
    PlantationDrive,
    PlantationZone,
    ReplacementRecord,
    Sapling,
    User,
    Volunteer,
)
from services.qr_service import generate_sapling_qr
from services.reminder_service import sync_reminders


def seed_sample_data(force_reset: bool = False, base_url: str = "http://127.0.0.1:5000") -> bool:
    """
    Populate realistic community plantation sample data if database is empty
    (or when force_reset=True from the Admin Panel).
    """
    if not force_reset and User.query.first() is not None:
        return False

    if force_reset:
        # Clear tables in dependency order
        db.session.query(ReplacementRecord).delete()
        db.session.query(CareAction).delete()
        db.session.query(InspectionRecord).delete()
        db.session.query(DriveParticipant).delete()
        db.session.query(Sapling).delete()
        db.session.query(PlantationDrive).delete()
        db.session.query(PlantationZone).delete()
        db.session.query(Volunteer).delete()
        db.session.query(User).delete()
        db.session.commit()

    today = date.today()

    # 1. Users & Volunteers
    admin_user = User(
        username="admin",
        email="admin@greenwatch.edu",
        full_name="Dr. Meera Nair (Program Coordinator)",
        role="admin",
    )
    admin_user.set_password("Admin@123")
    db.session.add(admin_user)

    volunteer_specs = [
        ("aarav", "aarav@greenwatch.edu", "Aarav Sharma", "B.Sc. Environmental Science", "+91-98110-22001", 105),
        ("priya", "priya@greenwatch.edu", "Priya Verma", "Botany & Ecology Club", "+91-98110-22002", 95),
        ("rohan", "rohan@greenwatch.edu", "Rohan Kulkarni", "NSS Eco Wing", "+91-98110-22003", 75),
        ("ananya", "ananya@greenwatch.edu", "Ananya Iyer", "Civil & Green Infrastructure", "+91-98110-22004", 55),
        ("kabir", "kabir@greenwatch.edu", "Kabir Mehta", "Community Eco Volunteers", "+91-98110-22005", 30),
    ]

    volunteers: list[Volunteer] = []
    for uname, email, fname, dept, phone, joined_days in volunteer_specs:
        u = User(username=uname, email=email, full_name=fname, role="volunteer")
        u.set_password("Volunteer@123")
        db.session.add(u)
        db.session.flush()
        v = Volunteer(
            user_id=u.id,
            phone=phone,
            department=dept,
            bio=f"Active tree plantation caretaker in {dept}.",
            joined_at=today - timedelta(days=joined_days),
        )
        db.session.add(v)
        volunteers.append(v)

    db.session.flush()

    # 2. Plantation Zones
    zones_data = [
        (
            "North Campus Bio-Park",
            "Z-NBP",
            "Northern biodiversity belt along the central park lawn and walking trail.",
            28.6915,
            77.2102,
            40,
            "Alluvial Loam",
        ),
        (
            "Botanical Ridge Garden",
            "Z-BRG",
            "Elevated ridge garden dedicated to native shade and medicinal trees.",
            28.6889,
            77.2135,
            35,
            "Sandy Loam",
        ),
        (
            "Eco Hostel Perimeter",
            "Z-EHP",
            "Green buffer corridor surrounding student residences and solar park.",
            28.6932,
            77.2078,
            30,
            "Clay Loam",
        ),
        (
            "Community Lakefront Belt",
            "Z-CLB",
            "Moisture-rich shoreline restoration zone near the retention pond.",
            28.6868,
            77.2091,
            35,
            "Silty Loam",
        ),
    ]
    zones: list[PlantationZone] = []
    for name, code, desc, lat, lng, target, soil in zones_data:
        z = PlantationZone(
            name=name,
            code=code,
            area_description=desc,
            latitude=lat,
            longitude=lng,
            target_saplings=target,
            soil_type=soil,
        )
        db.session.add(z)
        zones.append(z)
    db.session.flush()

    # 3. Plantation Drives
    drives_data = [
        (
            "Monsoon Green Campus Drive",
            "Flagship community plantation drive establishing native shade canopy across green zones.",
            today - timedelta(days=96),
            "North Campus Bio-Park & Ridge Garden",
            zones[0].id,
            "Dr. Meera Nair",
            50,
            "Completed",
        ),
        (
            "Clean Air Eco-Corridor Initiative",
            "Student-led buffer plantation drive around hostel perimeter and walkways.",
            today - timedelta(days=42),
            "Eco Hostel Perimeter",
            zones[2].id,
            "Aarav Sharma",
            40,
            "Completed",
        ),
        (
            "Community Biodiversity Restoration Week",
            "Ongoing community drive adding native fruit and medicinal saplings.",
            today - timedelta(days=9),
            "Community Lakefront Belt",
            zones[3].id,
            "Priya Verma",
            35,
            "Active",
        ),
        (
            "Winter Canopy Expansion Drive",
            "Upcoming collaborative sapling drive welcoming new community volunteers.",
            today + timedelta(days=12),
            "Botanical Ridge Garden",
            zones[1].id,
            "Dr. Meera Nair",
            45,
            "Upcoming",
        ),
    ]
    drives: list[PlantationDrive] = []
    for title, desc, ddate, loc, zid, org, target, status in drives_data:
        d = PlantationDrive(
            title=title,
            description=desc,
            drive_date=ddate,
            location=loc,
            zone_id=zid,
            organizer_name=org,
            target_count=target,
            status=status,
        )
        db.session.add(d)
        drives.append(d)
    db.session.flush()

    # Drive participants
    participation_pairs = [
        (0, 0, "Lead Planter"),
        (0, 1, "Species Logger"),
        (0, 2, "Field Volunteer"),
        (1, 0, "Coordinator"),
        (1, 2, "Watering Lead"),
        (1, 3, "GIS Mapper"),
        (2, 1, "Drive Co-Lead"),
        (2, 3, "Planter"),
        (2, 4, "Planter"),
    ]
    for d_idx, v_idx, role_name in participation_pairs:
        db.session.add(
            DriveParticipant(
                drive_id=drives[d_idx].id,
                volunteer_id=volunteers[v_idx].id,
                role_in_drive=role_name,
            )
        )

    # 4. Saplings & Dated Inspection Histories
    # Format: (code, species, zone_idx, vol_idx, drive_idx, days_ago, lat, lng, loc_detail, inspections_spec, adopted_by)
    # inspections_spec: list of (days_after_planting, condition, inspector_name, height_cm, watering_done, milestone, notes, action_req)
    saplings_spec = [
        (
            "SAP-2026-0001", "Neem (Azadirachta indica)", 0, 0, 0, 96, 28.6918, 77.2105,
            "Gate 2 Main Avenue Plot A1",
            [
                (7, "Alive", "Aarav Sharma", 42.0, True, "7-Day", "Healthy root establishment and fresh shoots.", ""),
                (30, "Alive", "Priya Verma", 54.5, True, "30-Day", "Steady stem thickening; mulching intact.", ""),
                (60, "Alive", "Dr. Meera Nair", 68.0, True, "60-Day", "Vigorous foliage growth.", ""),
                (90, "Alive", "Aarav Sharma", 84.5, True, "90-Day", "Well established canopy.", ""),
            ],
            "Aarav Sharma",
        ),
        (
            "SAP-2026-0002", "Peepal (Ficus religiosa)", 0, 1, 0, 96, 28.6912, 77.2108,
            "Bio-Park Meditation Corner",
            [
                (7, "Alive", "Priya Verma", 38.0, True, "7-Day", "Good leaf turgor.", ""),
                (31, "Needs Attention", "Priya Verma", 43.0, False, "30-Day", "Topsoil dry; slight leaf curling.", "Increase watering frequency"),
                (60, "Alive", "Aarav Sharma", 58.0, True, "60-Day", "Recovered well after mulching & watering.", ""),
                (91, "Alive", "Dr. Meera Nair", 73.0, True, "90-Day", "Thriving with zero pest stress.", ""),
            ],
            "Priya Verma",
        ),
        (
            "SAP-2026-0003", "Ashoka (Saraca asoca)", 0, 2, 0, 95, 28.6921, 77.2098,
            "Library Lawn Edge B4",
            [
                (7, "Alive", "Rohan Kulkarni", 45.0, True, "7-Day", "Upright stem, tree guard secured.", ""),
                (30, "Alive", "Rohan Kulkarni", 53.0, True, "30-Day", "Healthy dark green leaves.", ""),
                (62, "Needs Attention", "Aarav Sharma", 60.0, False, "60-Day", "Aphid spots observed on lower leaves.", "Neem oil foliar spray"),
            ],
            None,
        ),
        (
            "SAP-2026-0004", "Banyan (Ficus benghalensis)", 1, 0, 0, 94, 28.6892, 77.2131,
            "Ridge Observation Point",
            [
                (7, "Alive", "Aarav Sharma", 50.0, True, "7-Day", "Strong initial vigor.", ""),
                (30, "Alive", "Dr. Meera Nair", 64.0, True, "30-Day", "Expanding crown.", ""),
                (60, "Alive", "Priya Verma", 79.0, True, "60-Day", "Good moisture retention.", ""),
                (90, "Alive", "Aarav Sharma", 96.0, True, "90-Day", "Milestone 90 passed with high vigor.", ""),
            ],
            "Rohan Kulkarni",
        ),
        (
            "SAP-2026-0005", "Jamun (Syzygium cumini)", 1, 1, 0, 94, 28.6885, 77.2139,
            "Medicinal Grove Sector 2",
            [
                (8, "Alive", "Priya Verma", 41.0, True, "7-Day", "Settled cleanly.", ""),
                (32, "Needs Attention", "Rohan Kulkarni", 42.5, False, "30-Day", "Animal grazing damage on bamboo guard.", "Repair protective mesh"),
                (61, "Dead", "Dr. Meera Nair", 42.5, False, "60-Day", "Stem dried completely after root collar rot.", "Replace sapling"),
            ],
            None,
        ),
        (
            "SAP-2026-0006", "Jamun (Syzygium cumini)", 1, 1, 0, 28, 28.6886, 77.2140,
            "Medicinal Grove Sector 2 (Replacement)",
            [
                (7, "Alive", "Priya Verma", 46.0, True, "7-Day", "Replacement sapling thriving with reinforced guard.", ""),
            ],
            None,
        ),
        (
            "SAP-2026-0007", "Gulmohar (Delonix regia)", 1, 3, 0, 92, 28.6896, 77.2142,
            "Ridge East Slope",
            [
                (7, "Alive", "Ananya Iyer", 48.0, True, "7-Day", "Feathery leaves intact.", ""),
                (30, "Alive", "Ananya Iyer", 63.0, True, "30-Day", "Rapid vertical growth.", ""),
                (60, "Alive", "Priya Verma", 77.0, True, "60-Day", "Healthy canopy.", ""),
            ],
            "Ananya Iyer",
        ),
        (
            "SAP-2026-0008", "Arjun (Terminalia arjuna)", 3, 0, 0, 90, 28.6870, 77.2089,
            "Lakefront West Bank",
            [
                (7, "Alive", "Aarav Sharma", 44.0, True, "7-Day", "Moist soil supports quick rooting.", ""),
                (30, "Alive", "Aarav Sharma", 59.0, True, "30-Day", "Strong stem.", ""),
                (60, "Alive", "Dr. Meera Nair", 74.0, True, "60-Day", "Lush foliage.", ""),
                (89, "Alive", "Aarav Sharma", 91.0, True, "90-Day", "Excellent survival milestone.", ""),
            ],
            None,
        ),
        (
            "SAP-2026-0009", "Amaltas (Cassia fistula)", 2, 2, 1, 42, 28.6934, 77.2076,
            "Hostel North Courtyard",
            [
                (7, "Alive", "Rohan Kulkarni", 39.0, True, "7-Day", "Good start.", ""),
                (30, "Alive", "Aarav Sharma", 52.0, True, "30-Day", "New lateral buds visible.", ""),
            ],
            "Kabir Mehta",
        ),
        (
            "SAP-2026-0010", "Neem (Azadirachta indica)", 2, 3, 1, 42, 28.6930, 77.2082,
            "Solar Park Fence Line",
            [
                (7, "Alive", "Ananya Iyer", 43.0, True, "7-Day", "Stable.", ""),
                (31, "Needs Attention", "Ananya Iyer", 47.0, False, "30-Day", "Compacted soil around base; slow growth.", "Loosen soil & compost"),
            ],
            None,
        ),
        (
            "SAP-2026-0011", "Peepal (Ficus religiosa)", 2, 0, 1, 41, 28.6928, 77.2074,
            "Hostel Cycle Stand Green Strip",
            [
                (7, "Alive", "Aarav Sharma", 40.0, True, "7-Day", "Healthy.", ""),
                (30, "Alive", "Priya Verma", 55.0, True, "30-Day", "Vigorous growth.", ""),
            ],
            None,
        ),
        (
            "SAP-2026-0012", "Ashoka (Saraca asoca)", 2, 2, 1, 41, 28.6936, 77.2084,
            "Hostel Gate Avenue",
            [
                (8, "Needs Attention", "Rohan Kulkarni", 37.0, False, "7-Day", "Wilting due to heat.", "Urgent watering & shade net"),
                (29, "Dead", "Dr. Meera Nair", 37.0, False, "30-Day", "Failed to recover after heat stress.", "Replace with Neem or Arjun"),
            ],
            None,
        ),
        (
            "SAP-2026-0013", "Arjun (Terminalia arjuna)", 3, 1, 1, 40, 28.6865, 77.2094,
            "Lakefront South Trail",
            [
                (7, "Alive", "Priya Verma", 47.0, True, "7-Day", "Thrive near pond bank.", ""),
                (30, "Alive", "Priya Verma", 62.0, True, "30-Day", "Strong root grip.", ""),
            ],
            None,
        ),
        (
            "SAP-2026-0014", "Banyan (Ficus benghalensis)", 0, 3, 1, 38, 28.6914, 77.2096,
            "Bio-Park Amphitheatre Edge",
            [
                (7, "Alive", "Ananya Iyer", 45.0, True, "7-Day", "Healthy.", ""),
            ],
            None,
        ),
        (
            "SAP-2026-0015", "Neem (Azadirachta indica)", 1, 4, 1, 36, 28.6888, 77.2128,
            "Botanical Ridge Entrance",
            [
                (7, "Alive", "Kabir Mehta", 42.0, True, "7-Day", "Initial check satisfactory.", ""),
                (28, "Alive", "Aarav Sharma", 54.0, False, "30-Day", "Healthy but soil slightly dry.", "Schedule watering"),
            ],
            None,
        ),
        (
            "SAP-2026-0016", "Gulmohar (Delonix regia)", 3, 4, 2, 10, 28.6872, 77.2097,
            "Lakefront Viewing Deck",
            [
                (7, "Alive", "Kabir Mehta", 39.5, True, "7-Day", "Passed Day 7 check cleanly.", ""),
            ],
            None,
        ),
        (
            "SAP-2026-0017", "Jamun (Syzygium cumini)", 3, 1, 2, 10, 28.6866, 77.2086,
            "Lakefront Reed Bed",
            [
                (7, "Needs Attention", "Priya Verma", 36.0, True, "7-Day", "Minor waterlogging around pit.", "Improve pit drainage"),
            ],
            None,
        ),
        (
            "SAP-2026-0018", "Amaltas (Cassia fistula)", 0, 2, 2, 9, 28.6919, 77.2111,
            "Bio-Park East Lawn",
            [],
            None,
        ),
        (
            "SAP-2026-0019", "Ashoka (Saraca asoca)", 2, 3, 2, 9, 28.6931, 77.2071,
            "Hostel Study Garden",
            [],
            None,
        ),
        (
            "SAP-2026-0020", "Neem (Azadirachta indica)", 1, 0, 2, 8, 28.6894, 77.2136,
            "Ridge Canopy Plot C2",
            [
                (7, "Alive", "Aarav Sharma", 43.0, True, "7-Day", "Strong stem and fresh shoots.", ""),
            ],
            "Aarav Sharma",
        ),
        (
            "SAP-2026-0021", "Peepal (Ficus religiosa)", 3, 4, 2, 4, 28.6869, 77.2099,
            "Lakefront Bird Sanctuary Corner",
            [],
            None,
        ),
        (
            "SAP-2026-0022", "Arjun (Terminalia arjuna)", 0, 1, 2, 3, 28.6911, 77.2100,
            "Bio-Park Rainwater Channel",
            [],
            None,
        ),
        (
            "SAP-2026-0023", "Amaltas (Cassia fistula)", 1, 2, 2, 2, 28.6890, 77.2125,
            "Ridge Pollinator Patch",
            [],
            None,
        ),
        (
            "SAP-2026-0024", "Gulmohar (Delonix regia)", 2, 4, 2, 65, 28.6933, 77.2089,
            "Eco Hostel South Corner",
            [
                (7, "Alive", "Kabir Mehta", 41.0, True, "7-Day", "Good start.", ""),
                (30, "Alive", "Rohan Kulkarni", 56.0, True, "30-Day", "Steady growth.", ""),
            ],
            None,
        ),
    ]

    qr_folder = current_app.config["QR_CODE_FOLDER"]
    created_saplings: list[Sapling] = []

    for (
        code,
        species,
        z_idx,
        v_idx,
        d_idx,
        days_ago,
        lat,
        lng,
        loc_detail,
        insp_list,
        adopted_by,
    ) in saplings_spec:
        pdate = today - timedelta(days=days_ago)
        vol = volunteers[v_idx]
        s = Sapling(
            sapling_code=code,
            species_name=species,
            location_detail=loc_detail,
            zone_id=zones[z_idx].id,
            plantation_date=pdate,
            planter_name=vol.display_name,
            volunteer_id=vol.id,
            drive_id=drives[d_idx].id,
            latitude=lat,
            longitude=lng,
            watering_interval_days=7,
            adopted_by=adopted_by,
            adopted_at=pdate if adopted_by else None,
            is_replaced=(code == "SAP-2026-0005"),
        )
        s.qr_code_path = generate_sapling_qr(code, f"{base_url}/saplings/{code}", qr_folder)
        db.session.add(s)
        db.session.flush()
        created_saplings.append(s)

        for d_after, cond, insp_name, height, water_done, m_tag, notes, act_req in insp_list:
            rec = InspectionRecord(
                sapling_id=s.id,
                inspection_date=pdate + timedelta(days=d_after),
                condition=cond,
                inspector_name=insp_name,
                notes=notes,
                height_cm=height,
                watering_done=water_done,
                watering_details="10L basin watering & mulching" if water_done else "Watering pending",
                action_required=act_req,
                milestone_tag=m_tag,
            )
            db.session.add(rec)

    db.session.flush()

    # 5. Historical Care Actions & Dead Replacement Record
    # Resolved care action on SAP-2026-0002 (recovered at Day 60)
    db.session.add(
        CareAction(
            sapling_id=created_saplings[1].id,
            alert_type="Watering / Maintenance",
            action_taken="Applied organic mulch and deep basin watering",
            performed_by="Aarav Sharma",
            action_date=today - timedelta(days=58),
            status="Resolved",
            notes="Follow-up Day 60 inspection confirmed full recovery.",
        )
    )
    # In-progress care action on SAP-2026-0010
    db.session.add(
        CareAction(
            sapling_id=created_saplings[9].id,
            alert_type="Soil Care",
            action_taken="Loosened compacted topsoil and added vermicompost",
            performed_by="Ananya Iyer",
            action_date=today - timedelta(days=3),
            status="In Progress",
            notes="Monitoring leaf recovery over next 7 days.",
        )
    )
    # Replacement record linking SAP-2026-0005 (dead) -> SAP-2026-0006 (new Jamun)
    db.session.add(
        ReplacementRecord(
            original_sapling_id=created_saplings[4].id,
            replacement_sapling_id=created_saplings[5].id,
            replacement_date=today - timedelta(days=28),
            reason="Root collar rot after grazing stress",
            replaced_by="Priya Verma",
            notes="Installed steel mesh tree guard around replacement pit.",
        )
    )

    db.session.commit()

    # 6. Generate persisted reminders & notifications
    sync_reminders(created_saplings)
    return True
