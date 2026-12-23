"""
CogniCompanion — Timeline Domain Models
=========================================
SQLAlchemy 2.0 ORM models for daily support:
  - medications  (prescriptions + dosage schedule)
  - routines     (recurring daily activities)
  - events       (appointments, outings, visits — timeline entries)
"""

import enum
import uuid
from datetime import date, datetime, time, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


# ── Enums ─────────────────────────────────────────────────────────────────────

class MedicationFrequency(str, enum.Enum):
    ONCE_DAILY = "ONCE_DAILY"
    TWICE_DAILY = "TWICE_DAILY"
    THREE_TIMES_DAILY = "THREE_TIMES_DAILY"
    FOUR_TIMES_DAILY = "FOUR_TIMES_DAILY"
    WEEKLY = "WEEKLY"
    AS_NEEDED = "AS_NEEDED"


class MedicationTiming(str, enum.Enum):
    BEFORE_BREAKFAST = "BEFORE_BREAKFAST"
    AFTER_BREAKFAST = "AFTER_BREAKFAST"
    BEFORE_LUNCH = "BEFORE_LUNCH"
    AFTER_LUNCH = "AFTER_LUNCH"
    BEFORE_DINNER = "BEFORE_DINNER"
    AFTER_DINNER = "AFTER_DINNER"
    BEDTIME = "BEDTIME"
    SPECIFIC_TIME = "SPECIFIC_TIME"  # Use scheduled_time field


class RoutineCategory(str, enum.Enum):
    MORNING = "MORNING"
    AFTERNOON = "AFTERNOON"
    EVENING = "EVENING"
    EXERCISE = "EXERCISE"
    MEAL = "MEAL"
    HYGIENE = "HYGIENE"
    SOCIAL = "SOCIAL"
    COGNITIVE = "COGNITIVE"
    GENERAL = "GENERAL"


class EventType(str, enum.Enum):
    VISIT = "VISIT"             # Family/friend visit
    APPOINTMENT = "APPOINTMENT" # Doctor / hospital
    OUTING = "OUTING"           # Going somewhere
    ACTIVITY = "ACTIVITY"       # Group activity / hobby
    GAME_SESSION = "GAME_SESSION"  # Cognitive game session
    GENERAL = "GENERAL"


class ReviewStatus(str, enum.Enum):
    """Separates source checking from qualified clinical/pharmacist review."""
    UNREVIEWED = "unreviewed"
    SOURCE_CHECKED = "source_checked"
    PROFESSIONALLY_REVIEWED = "professionally_reviewed"


class DoseEventType(str, enum.Enum):
    TAKEN = "taken"
    SNOOZED = "snoozed"
    SKIPPED = "skipped"
    MISSED = "missed"


class SafetyRuleType(str, enum.Enum):
    DUPLICATE_INGREDIENT = "duplicate_ingredient"
    DRUG_INTERACTION = "drug_interaction"
    GERIATRIC_BEERS = "geriatric_beers"


class SafetySeverity(str, enum.Enum):
    REVIEW = "review"
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


class AlertStatus(str, enum.Enum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class EscalationStatus(str, enum.Enum):
    RECORDED = "recorded"
    CAREGIVER_NOTIFIED = "caregiver_notified"
    CLINICIAN_REVIEW_REQUESTED = "clinician_review_requested"
    RESOLVED = "resolved"


class MedicationType(str, enum.Enum):
    PRESCRIBED = "prescribed"
    OTC = "otc"
    SUPPLEMENT = "supplement"


class AdverseSeverity(str, enum.Enum):
    MILD = "mild"
    MODERATE = "moderate"
    SEVERE = "severe"


# ── medications ───────────────────────────────────────────────────────────────

class Medication(Base):
    """
    Prescriptions the patient takes.

    The PME uses this to safely answer:
      "What medicine do I take after breakfast?"
    with appropriate disclaimers (blueprint Section 8 — Confidence & Safety Layer).
    """
    __tablename__ = "medications"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    dosage: Mapped[str | None] = mapped_column(String(100), nullable=True)   # e.g. "500 mg"
    frequency: Mapped[MedicationFrequency] = mapped_column(
        Enum(MedicationFrequency, name="medication_frequency"), nullable=False
    )
    timing: Mapped[MedicationTiming] = mapped_column(
        Enum(MedicationTiming, name="medication_timing"), nullable=False
    )
    scheduled_time: Mapped[time | None] = mapped_column(
        Time, nullable=True
    )  # Used when timing=SPECIFIC_TIME
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Non-destructive extensions for geriatric medication catalogue & provenance
    catalog_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("medicine_catalog.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    dose_unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    prescribed_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    indication: Mapped[str | None] = mapped_column(String(200), nullable=True)
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    entry_provenance: Mapped[str] = mapped_column(
        String(50), default="user_entered", nullable=False
    )
    verification_status: Mapped[str] = mapped_column(
        String(50), default="unverified", nullable=False
    )
    medication_type: Mapped[str] = mapped_column(
        String(30), default="prescribed", nullable=False
    )  # prescribed | otc | supplement
    is_prn: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    paused_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    catalog_entry: Mapped["MedicineCatalog | None"] = relationship("MedicineCatalog")
    schedules: Mapped[list["MedicationSchedule"]] = relationship(
        "MedicationSchedule", back_populates="medication", cascade="all, delete-orphan"
    )
    adherence_logs: Mapped[list["MedicationAdherenceLog"]] = relationship(
        "MedicationAdherenceLog", back_populates="medication", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Medication id={self.id} name={self.name!r} patient_id={self.patient_id}>"


class MedicationSchedule(Base):
    """
    Prescribed schedule for a patient's medication (separate from catalogue & med record).
    Supports multiple doses per day (morning, evening, etc.) and day-of-week bitmask.
    """
    __tablename__ = "medication_schedules"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    medication_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("medications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scheduled_time: Mapped[time] = mapped_column(Time, nullable=False)
    dose_amount: Mapped[str | None] = mapped_column(String(100), nullable=True)
    days_of_week: Mapped[int] = mapped_column(Integer, default=127, nullable=False)
    timing_label: Mapped[MedicationTiming] = mapped_column(
        Enum(MedicationTiming, name="medication_timing", create_type=False),
        default=MedicationTiming.SPECIFIC_TIME,
        nullable=False,
    )
    timezone_name: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    medication: Mapped[Medication] = relationship("Medication", back_populates="schedules")


class MedicationAdherenceLog(Base):
    """
    Tracks whether a medication dose was taken, snoozed, skipped, or missed.
    Supports both legacy per-medication-day logs and schedule-specific dose occurrences
    with idempotency via client_event_id and dose_occurrence_key.
    """
    __tablename__ = "medication_adherence_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    medication_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("medications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    schedule_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("medication_schedules.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    client_event_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), unique=True, nullable=True, index=True
    )
    dose_occurrence_key: Mapped[str | None] = mapped_column(
        String(140), nullable=True, index=True
    )
    log_date: Mapped[date] = mapped_column(Date, nullable=False)
    taken: Mapped[bool] = mapped_column(Boolean, nullable=False)
    event_type: Mapped[DoseEventType] = mapped_column(
        Enum(
            DoseEventType,
            name="dose_event_type",
            values_callable=lambda x: [e.value for e in x],
        ),
        default=DoseEventType.TAKEN,
        nullable=False,
    )
    scheduled_timestamp: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    taken_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    event_timestamp: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    skip_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    event_source: Mapped[str | None] = mapped_column(String(50), nullable=True)
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    medication: Mapped[Medication] = relationship("Medication", back_populates="adherence_logs")
    schedule: Mapped[MedicationSchedule | None] = relationship("MedicationSchedule")

    def __repr__(self) -> str:
        return f"<MedicationAdherenceLog medication_id={self.medication_id} date={self.log_date} event={self.event_type}>"


# ── routines ──────────────────────────────────────────────────────────────────

class Routine(Base):
    """
    A recurring daily activity in the patient's schedule.

    Examples: "08:00 Breakfast", "10:00 Walk", "14:00 Rest".
    Drives the daily prompt: "You have [routine] now."
    """
    __tablename__ = "routines"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[RoutineCategory] = mapped_column(
        Enum(RoutineCategory, name="routine_category"), nullable=False
    )
    scheduled_time: Mapped[time] = mapped_column(Time, nullable=False)
    # Day-of-week bitmask: Mon=1, Tue=2, Wed=4, Thu=8, Fri=16, Sat=32, Sun=64
    # Default 127 = every day
    days_of_week: Mapped[int] = mapped_column(Integer, default=127, nullable=False)
    icon_emoji: Mapped[str | None] = mapped_column(String(10), nullable=True)  # e.g. "🍳"
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    def __repr__(self) -> str:
        return f"<Routine id={self.id} title={self.title!r} time={self.scheduled_time}>"


# ── events ────────────────────────────────────────────────────────────────────

class Event(Base):
    """
    One-off events on the patient's timeline.

    These are distinct from recurring Routines — they represent specific
    appointments, visits, or outings logged by caregivers.
    Also auto-created when a GameSession completes (type=GAME_SESSION).
    """
    __tablename__ = "events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[EventType] = mapped_column(
        Enum(EventType, name="event_type"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    start_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    end_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    icon_emoji: Mapped[str | None] = mapped_column(String(10), nullable=True)

    # Link to a related memory, if any
    linked_memory_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("memories.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    def __repr__(self) -> str:
        return f"<Event id={self.id} type={self.event_type} title={self.title!r}>"


# ── Medicine Catalogue, Sources, Safety Rules & Alerts ────────────────────────

class MedicineSource(Base):
    """Reference documents and metadata backing catalogue entries and safety rules."""
    __tablename__ = "medicine_sources"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    source_code: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    publisher: Mapped[str] = mapped_column(String(200), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    publication_date: Mapped[str | None] = mapped_column(String(50), nullable=True)
    last_checked_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class MedicineCatalog(Base):
    """
    Curated generic medicine catalogue (what a medicine is).
    Strictly separate from patient_medications and medication_schedules.
    """
    __tablename__ = "medicine_catalog"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    generic_name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    normalized_ingredients: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    brand_names: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    clinical_area: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    therapeutic_class: Mapped[str] = mapped_column(String(150), nullable=False)
    dosage_forms_strengths: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    general_info: Mapped[str | None] = mapped_column(Text, nullable=True)
    precautions: Mapped[str | None] = mapped_column(Text, nullable=True)
    has_safety_rule: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("medicine_sources.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    review_status: Mapped[ReviewStatus] = mapped_column(
        Enum(
            ReviewStatus,
            name="review_status",
            values_callable=lambda x: [e.value for e in x],
        ),
        default=ReviewStatus.UNREVIEWED,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    source: Mapped[MedicineSource | None] = relationship("MedicineSource")


class MedicineSafetyRule(Base):
    """
    Versioned deterministic safety rules with explicit evidence and review status.
    Clinical rules remain inactive (is_active=False) until source-verified.
    """
    __tablename__ = "medicine_safety_rules"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    rule_code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    rule_type: Mapped[SafetyRuleType] = mapped_column(
        Enum(
            SafetyRuleType,
            name="safety_rule_type",
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
        index=True,
    )
    ingredient_a: Mapped[str | None] = mapped_column(String(150), nullable=True, index=True)
    ingredient_b: Mapped[str | None] = mapped_column(String(150), nullable=True, index=True)
    context_condition: Mapped[str | None] = mapped_column(String(200), nullable=True)
    severity: Mapped[SafetySeverity] = mapped_column(
        Enum(
            SafetySeverity,
            name="safety_severity",
            values_callable=lambda x: [e.value for e in x],
        ),
        default=SafetySeverity.REVIEW,
        nullable=False,
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action: Mapped[str] = mapped_column(
        Text,
        default="Discuss this with a doctor or pharmacist. Do not change medication based on this alert.",
        nullable=False,
    )
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("medicine_sources.id", ondelete="SET NULL"),
        nullable=True,
    )
    evidence_source: Mapped[str] = mapped_column(String(300), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    review_status: Mapped[ReviewStatus] = mapped_column(
        Enum(
            ReviewStatus,
            name="review_status",
            create_type=False,
            values_callable=lambda x: [e.value for e in x],
        ),
        default=ReviewStatus.UNREVIEWED,
        nullable=False,
    )
    rule_version: Mapped[str] = mapped_column(String(30), default="1.0", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    source: Mapped[MedicineSource | None] = relationship("MedicineSource")


class MedicationAlert(Base):
    """Patient-specific deterministic safety alerts and caregiver acknowledgement."""
    __tablename__ = "medication_alerts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rule_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("medicine_safety_rules.id", ondelete="SET NULL"),
        nullable=True,
    )
    rule_code: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False)
    severity: Mapped[SafetySeverity] = mapped_column(
        Enum(
            SafetySeverity,
            name="safety_severity",
            create_type=False,
            values_callable=lambda x: [e.value for e in x],
        ),
        default=SafetySeverity.REVIEW,
        nullable=False,
    )
    affected_medication_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[AlertStatus] = mapped_column(
        Enum(
            AlertStatus,
            name="alert_status",
            values_callable=lambda x: [e.value for e in x],
        ),
        default=AlertStatus.OPEN,
        nullable=False,
    )
    acknowledged_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class AdverseEventReport(Base):
    """User-reported symptoms after taking a medicine (PvPI-aligned context)."""
    __tablename__ = "adverse_event_reports"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    medication_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    symptoms: Mapped[str] = mapped_column(Text, nullable=False)
    onset_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    reporter_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reporter_role: Mapped[str] = mapped_column(String(30), nullable=False)
    escalation_status: Mapped[EscalationStatus] = mapped_column(
        Enum(
            EscalationStatus,
            name="escalation_status",
            values_callable=lambda x: [e.value for e in x],
        ),
        default=EscalationStatus.RECORDED,
        nullable=False,
    )
    severity: Mapped[AdverseSeverity] = mapped_column(
        Enum(
            AdverseSeverity,
            name="adverse_severity",
            values_callable=lambda x: [e.value for e in x],
        ),
        default=AdverseSeverity.MILD,
        nullable=False,
    )
    recent_med_change: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    context_note: Mapped[str | None] = mapped_column(Text, nullable=True)


class MedicationAuditLog(Base):
    """Immutable audit trail for medication additions, updates, pauses, and schedule changes."""
    __tablename__ = "medication_audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    actor_role: Mapped[str] = mapped_column(String(30), nullable=False)
    action: Mapped[str] = mapped_column(String(60), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    before_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    after_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
