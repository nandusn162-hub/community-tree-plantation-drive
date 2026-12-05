from datetime import date, datetime
from werkzeug.security import check_password_hash, generate_password_hash
from extensions import db


class User(db.Model):
    """Application user account supporting admin and volunteer roles."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="volunteer")  # admin | volunteer
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    volunteer_profile = db.relationship(
        "Volunteer", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    inspections = db.relationship("InspectionRecord", back_populates="inspector_user")
    notifications = db.relationship(
        "Notification", back_populates="user", cascade="all, delete-orphan"
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    def __repr__(self) -> str:
        return f"<User {self.username} ({self.role})>"


class Volunteer(db.Model):
    """Volunteer profile linked to a user account."""

    __tablename__ = "volunteers"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    phone = db.Column(db.String(30), default="")
    department = db.Column(db.String(120), default="Environmental Science")
    bio = db.Column(db.Text, default="")
    joined_at = db.Column(db.Date, nullable=False, default=date.today)

    user = db.relationship("User", back_populates="volunteer_profile")
    saplings = db.relationship("Sapling", back_populates="volunteer")
    drive_participations = db.relationship(
        "DriveParticipant", back_populates="volunteer", cascade="all, delete-orphan"
    )

    @property
    def display_name(self) -> str:
        return self.user.full_name if self.user else f"Volunteer #{self.id}"

    @property
    def saplings_count(self) -> int:
        return len(self.saplings)

    def __repr__(self) -> str:
        return f"<Volunteer {self.display_name}>"


class PlantationZone(db.Model):
    """Geographical plantation zone or campus/community sector."""

    __tablename__ = "plantation_zones"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    code = db.Column(db.String(20), unique=True, nullable=False)
    area_description = db.Column(db.Text, default="")
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    target_saplings = db.Column(db.Integer, nullable=False, default=100)
    soil_type = db.Column(db.String(80), default="Loamy")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    saplings = db.relationship("Sapling", back_populates="zone")
    drives = db.relationship("PlantationDrive", back_populates="zone")

    def __repr__(self) -> str:
        return f"<PlantationZone {self.code}: {self.name}>"


class PlantationDrive(db.Model):
    """Community tree plantation event/drive."""

    __tablename__ = "plantation_drives"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, default="")
    drive_date = db.Column(db.Date, nullable=False, default=date.today)
    location = db.Column(db.String(160), nullable=False)
    zone_id = db.Column(db.Integer, db.ForeignKey("plantation_zones.id"), nullable=True)
    organizer_name = db.Column(db.String(120), nullable=False)
    target_count = db.Column(db.Integer, nullable=False, default=50)
    status = db.Column(db.String(30), nullable=False, default="Completed")  # Upcoming | Active | Completed
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    zone = db.relationship("PlantationZone", back_populates="drives")
    saplings = db.relationship("Sapling", back_populates="drive")
    participants = db.relationship(
        "DriveParticipant", back_populates="drive", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<PlantationDrive {self.title}>"


class DriveParticipant(db.Model):
    """Association record tracking volunteer participation in plantation drives."""

    __tablename__ = "drive_participants"
    __table_args__ = (
        db.UniqueConstraint("drive_id", "volunteer_id", name="uq_drive_volunteer"),
    )

    id = db.Column(db.Integer, primary_key=True)
    drive_id = db.Column(db.Integer, db.ForeignKey("plantation_drives.id"), nullable=False)
    volunteer_id = db.Column(db.Integer, db.ForeignKey("volunteers.id"), nullable=False)
    role_in_drive = db.Column(db.String(80), default="Planter & Caretaker")
    joined_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    drive = db.relationship("PlantationDrive", back_populates="participants")
    volunteer = db.relationship("Volunteer", back_populates="drive_participations")


class Sapling(db.Model):
    """Centralized digital register entry for an individual planted sapling."""

    __tablename__ = "saplings"

    id = db.Column(db.Integer, primary_key=True)
    sapling_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    species_name = db.Column(db.String(120), nullable=False, index=True)
    location_detail = db.Column(db.String(200), nullable=False)
    zone_id = db.Column(db.Integer, db.ForeignKey("plantation_zones.id"), nullable=False)
    plantation_date = db.Column(db.Date, nullable=False, default=date.today, index=True)
    planter_name = db.Column(db.String(120), nullable=False, index=True)
    volunteer_id = db.Column(db.Integer, db.ForeignKey("volunteers.id"), nullable=True)
    drive_id = db.Column(db.Integer, db.ForeignKey("plantation_drives.id"), nullable=True)
    initial_photo = db.Column(db.String(255), nullable=True)
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    qr_code_path = db.Column(db.String(255), nullable=True)
    watering_interval_days = db.Column(db.Integer, nullable=False, default=7)
    adopted_by = db.Column(db.String(120), nullable=True)
    adopted_at = db.Column(db.Date, nullable=True)
    is_replaced = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    zone = db.relationship("PlantationZone", back_populates="saplings")
    volunteer = db.relationship("Volunteer", back_populates="saplings")
    drive = db.relationship("PlantationDrive", back_populates="saplings")
    inspections = db.relationship(
        "InspectionRecord",
        back_populates="sapling",
        order_by="desc(InspectionRecord.inspection_date), desc(InspectionRecord.id)",
        cascade="all, delete-orphan",
    )
    care_actions = db.relationship(
        "CareAction",
        back_populates="sapling",
        order_by="desc(CareAction.action_date), desc(CareAction.id)",
        cascade="all, delete-orphan",
    )
    replacements_for = db.relationship(
        "ReplacementRecord",
        foreign_keys="ReplacementRecord.original_sapling_id",
        back_populates="original_sapling",
        cascade="all, delete-orphan",
    )
    notifications = db.relationship(
        "Notification", back_populates="sapling", cascade="all, delete-orphan"
    )

    @property
    def latest_inspection(self):
        """Return the most recent dated inspection record, or None if uninspected."""
        if not self.inspections:
            return None
        return self.inspections[0]

    @property
    def current_condition(self) -> str:
        """
        Determine current status strictly from the latest inspection record.
        Never assumes an uninspected sapling is Alive.
        """
        latest = self.latest_inspection
        if latest is None:
            return "Uninspected"
        return latest.condition

    @property
    def days_since_plantation(self) -> int:
        return max(0, (date.today() - self.plantation_date).days)

    @property
    def milestone_progress(self) -> list[dict]:
        """Compute 7, 30, 60, and 90-day inspection milestone statuses."""
        days = self.days_since_plantation
        insp_days = [
            (rec.inspection_date - self.plantation_date).days
            for rec in self.inspections
        ]
        milestones = []
        for target in (7, 30, 60, 90):
            # A milestone is satisfied if an inspection was logged on/after target - 2 days
            # within the milestone window (or at/after target day)
            completed = any(
                (target - 2) <= d <= (target + 14) or (target == 90 and d >= 88)
                for d in insp_days
            )
            if completed:
                status = "Completed"
            elif days > target + 3:
                status = "Overdue"
            elif days >= target - 2:
                status = "Due Now"
            else:
                status = "Upcoming"
            milestones.append(
                {
                    "day": target,
                    "label": f"Day {target}",
                    "status": status,
                }
            )
        return milestones

    @property
    def next_milestone_due(self):
        for m in self.milestone_progress:
            if m["status"] in ("Overdue", "Due Now", "Upcoming"):
                return m
        return None

    def __repr__(self) -> str:
        return f"<Sapling {self.sapling_code} ({self.species_name})>"


class InspectionRecord(db.Model):
    """
    Append-only dated inspection history record.
    Earlier inspection records must NEVER be deleted or overwritten.
    """

    __tablename__ = "inspection_records"

    id = db.Column(db.Integer, primary_key=True)
    sapling_id = db.Column(db.Integer, db.ForeignKey("saplings.id"), nullable=False, index=True)
    inspection_date = db.Column(db.Date, nullable=False, default=date.today, index=True)
    condition = db.Column(db.String(30), nullable=False)  # Alive | Needs Attention | Dead
    inspector_name = db.Column(db.String(120), nullable=False)
    inspector_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    notes = db.Column(db.Text, default="")
    photo_path = db.Column(db.String(255), nullable=True)
    height_cm = db.Column(db.Float, nullable=True)
    watering_done = db.Column(db.Boolean, nullable=False, default=False)
    watering_details = db.Column(db.String(200), default="")
    action_required = db.Column(db.String(255), default="")
    milestone_tag = db.Column(db.String(30), default="Periodic")  # 7-Day | 30-Day | 60-Day | 90-Day | Periodic
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    sapling = db.relationship("Sapling", back_populates="inspections")
    inspector_user = db.relationship("User", back_populates="inspections")
    care_actions = db.relationship("CareAction", back_populates="inspection")

    def __repr__(self) -> str:
        return f"<InspectionRecord #{self.id} Sapling={self.sapling_id} {self.condition}>"


class CareAction(db.Model):
    """Action history tracking interventions, watering/care, and alert resolution."""

    __tablename__ = "care_actions"

    id = db.Column(db.Integer, primary_key=True)
    sapling_id = db.Column(db.Integer, db.ForeignKey("saplings.id"), nullable=False, index=True)
    inspection_id = db.Column(db.Integer, db.ForeignKey("inspection_records.id"), nullable=True)
    alert_type = db.Column(db.String(60), nullable=False, default="Maintenance")
    action_taken = db.Column(db.String(200), nullable=False)
    performed_by = db.Column(db.String(120), nullable=False)
    action_date = db.Column(db.Date, nullable=False, default=date.today)
    status = db.Column(db.String(30), nullable=False, default="Resolved")  # Open | In Progress | Resolved
    resolved_at = db.Column(db.DateTime, nullable=True)
    notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    sapling = db.relationship("Sapling", back_populates="care_actions")
    inspection = db.relationship("InspectionRecord", back_populates="care_actions")

    def __repr__(self) -> str:
        return f"<CareAction #{self.id} {self.alert_type} ({self.status})>"


class ReplacementRecord(db.Model):
    """Tracks replacement of dead saplings with new saplings."""

    __tablename__ = "replacement_records"

    id = db.Column(db.Integer, primary_key=True)
    original_sapling_id = db.Column(
        db.Integer, db.ForeignKey("saplings.id"), nullable=False
    )
    replacement_sapling_id = db.Column(
        db.Integer, db.ForeignKey("saplings.id"), nullable=True
    )
    replacement_date = db.Column(db.Date, nullable=False, default=date.today)
    reason = db.Column(db.String(200), nullable=False)
    replaced_by = db.Column(db.String(120), nullable=False)
    notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    original_sapling = db.relationship(
        "Sapling",
        foreign_keys=[original_sapling_id],
        back_populates="replacements_for",
    )
    replacement_sapling = db.relationship(
        "Sapling", foreign_keys=[replacement_sapling_id]
    )


class Notification(db.Model):
    """Persisted reminders and system alerts for inspections, watering, and overdue follow-ups."""

    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    sapling_id = db.Column(db.Integer, db.ForeignKey("saplings.id"), nullable=True)
    category = db.Column(
        db.String(40), nullable=False
    )  # inspection_due | overdue | watering | attention_required
    priority = db.Column(db.String(20), nullable=False, default="Medium")  # High | Medium | Low
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, nullable=False)
    due_date = db.Column(db.Date, nullable=True)
    unique_key = db.Column(db.String(120), unique=True, nullable=True, index=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    read_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship("User", back_populates="notifications")
    sapling = db.relationship("Sapling", back_populates="notifications")

    def __repr__(self) -> str:
        return f"<Notification #{self.id} {self.category} read={self.is_read}>"
