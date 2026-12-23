"""
CogniCompanion — Timeline Domain Schemas
==========================================
Pydantic v2 models for Medications, MedicationAdherenceLogs,
Routines, Events, and the combined Timeline view.
"""

import uuid
from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, Field

from app.domains.timeline.models import (
    AdverseSeverity,
    AlertStatus,
    DoseEventType,
    EscalationStatus,
    EventType,
    MedicationFrequency,
    MedicationTiming,
    ReviewStatus,
    RoutineCategory,
    SafetySeverity,
)


# ── Medication Schemas ────────────────────────────────────────────────────────

class MedicationScheduleCreate(BaseModel):
    scheduled_time: time
    dose_amount: str | None = Field(default=None, max_length=100)
    days_of_week: int = Field(default=127, ge=1, le=127)
    timing_label: MedicationTiming = MedicationTiming.SPECIFIC_TIME
    timezone_name: str = Field(default="UTC", max_length=64)


class MedicationScheduleResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    medication_id: uuid.UUID
    scheduled_time: time
    dose_amount: str | None
    days_of_week: int
    timing_label: MedicationTiming
    timezone_name: str
    is_active: bool
    created_at: datetime


class CreateMedicationRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    dosage: str | None = Field(default=None, max_length=100)
    dose_unit: str | None = Field(default=None, max_length=50)
    frequency: MedicationFrequency
    timing: MedicationTiming
    scheduled_time: time | None = None
    start_date: date | None = None
    end_date: date | None = None
    notes: str | None = None
    catalog_id: uuid.UUID | None = None
    prescribed_by: str | None = Field(default=None, max_length=200)
    indication: str | None = Field(default=None, max_length=200)
    instructions: str | None = None
    entry_provenance: str = Field(default="user_entered", max_length=50)
    medication_type: Literal["prescribed", "otc", "supplement"] = "prescribed"
    is_prn: bool = False
    paused_until: date | None = None
    schedules: list[MedicationScheduleCreate] | None = None


class UpdateMedicationRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    dosage: str | None = None
    dose_unit: str | None = None
    frequency: MedicationFrequency | None = None
    timing: MedicationTiming | None = None
    scheduled_time: time | None = None
    start_date: date | None = None
    end_date: date | None = None
    notes: str | None = None
    catalog_id: uuid.UUID | None = None
    prescribed_by: str | None = None
    indication: str | None = None
    instructions: str | None = None
    medication_type: Literal["prescribed", "otc", "supplement"] | None = None
    is_prn: bool | None = None
    paused_until: date | None = None
    is_active: bool | None = None


class MedicationResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    patient_id: uuid.UUID
    catalog_id: uuid.UUID | None = None
    name: str
    dosage: str | None
    dose_unit: str | None = None
    frequency: MedicationFrequency
    timing: MedicationTiming
    scheduled_time: time | None
    start_date: date | None
    end_date: date | None
    notes: str | None
    prescribed_by: str | None = None
    indication: str | None = None
    instructions: str | None = None
    entry_provenance: str = "user_entered"
    verification_status: str = "unverified"
    medication_type: str = "prescribed"
    is_prn: bool = False
    paused_until: date | None = None
    is_active: bool
    created_at: datetime
    schedules: list[MedicationScheduleResponse] = Field(default_factory=list)


class LogMedicationRequest(BaseModel):
    log_date: date
    taken: bool
    taken_at: datetime | None = None
    notes: str | None = None
    schedule_id: uuid.UUID | None = None
    client_event_id: uuid.UUID | None = None
    event_type: DoseEventType | None = None
    scheduled_timestamp: datetime | None = None
    skip_reason: str | None = Field(default=None, max_length=300)
    event_source: str | None = Field(default="api", max_length=50)


class DoseEventRequest(BaseModel):
    event_type: DoseEventType
    log_date: date | None = None
    client_event_id: uuid.UUID | None = None
    scheduled_timestamp: datetime | None = None
    event_timestamp: datetime | None = None
    skip_reason: str | None = Field(default=None, max_length=300)
    notes: str | None = Field(default=None, max_length=300)
    event_source: str = Field(default="android_app", max_length=50)


class AdherenceLogResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    medication_id: uuid.UUID
    schedule_id: uuid.UUID | None = None
    client_event_id: uuid.UUID | None = None
    dose_occurrence_key: str | None = None
    log_date: date
    taken: bool
    event_type: DoseEventType
    scheduled_timestamp: datetime | None = None
    taken_at: datetime | None
    event_timestamp: datetime | None = None
    skip_reason: str | None = None
    event_source: str | None = None
    notes: str | None
    created_at: datetime


# ── Routine Schemas ───────────────────────────────────────────────────────────

class CreateRoutineRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    category: RoutineCategory
    scheduled_time: time
    days_of_week: int = Field(
        default=127,
        ge=1,
        le=127,
        description="Bitmask: Mon=1, Tue=2, Wed=4, Thu=8, Fri=16, Sat=32, Sun=64. 127=every day.",
    )
    icon_emoji: str | None = Field(default=None, max_length=10)


class UpdateRoutineRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    category: RoutineCategory | None = None
    scheduled_time: time | None = None
    days_of_week: int | None = Field(default=None, ge=1, le=127)
    icon_emoji: str | None = None
    is_active: bool | None = None


class RoutineResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    patient_id: uuid.UUID
    title: str
    description: str | None
    category: RoutineCategory
    scheduled_time: time
    days_of_week: int
    icon_emoji: str | None
    is_active: bool
    created_at: datetime


# ── Event Schemas ─────────────────────────────────────────────────────────────

class CreateEventRequest(BaseModel):
    event_type: EventType
    title: str = Field(min_length=1, max_length=300)
    description: str | None = None
    location: str | None = Field(default=None, max_length=200)
    start_time: datetime
    end_time: datetime | None = None
    icon_emoji: str | None = Field(default=None, max_length=10)
    linked_memory_id: uuid.UUID | None = None


class UpdateEventRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = None
    location: str | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    icon_emoji: str | None = None


class EventResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    patient_id: uuid.UUID
    event_type: EventType
    title: str
    description: str | None
    location: str | None
    start_time: datetime
    end_time: datetime | None
    icon_emoji: str | None
    linked_memory_id: uuid.UUID | None
    created_at: datetime


# ── Combined Timeline View ─────────────────────────────────────────────────────

class TimelineEntryResponse(BaseModel):
    """
    A single item in the unified timeline view.
    The `kind` field discriminates between entry types for the Flutter UI.
    """
    kind: Literal["routine", "medication", "event", "memory"]
    id: uuid.UUID
    title: str
    description: str | None = None
    icon_emoji: str | None = None
    timestamp: datetime        # Used for chronological sort
    display_time: str          # Human-readable e.g. "08:00"
    metadata: dict = Field(default_factory=dict)  # Type-specific extra fields


# ── Catalogue, Safety, Adherence Report & Adverse Events ──────────────────────

class MedicineSourceResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    source_code: str
    title: str
    publisher: str
    source_url: str | None
    publication_date: str | None
    last_checked_date: date | None
    notes: str | None


class MedicineCatalogResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    generic_name: str
    normalized_ingredients: list[str]
    brand_names: list[str]
    clinical_area: str
    therapeutic_class: str
    dosage_forms_strengths: list[str] | None
    general_info: str | None
    precautions: str | None
    has_safety_rule: bool
    source_verified: bool
    review_status: ReviewStatus
    is_active: bool
    source: MedicineSourceResponse | None = None


class MedicineCatalogPageResponse(BaseModel):
    items: list[MedicineCatalogResponse]
    total: int
    limit: int
    offset: int


class SafetyEvidenceResponse(BaseModel):
    source_title: str
    source_url: str | None = None
    rule_version: str = "1.0"
    source_verified: bool = False
    review_status: ReviewStatus


class MedicationAlertItemResponse(BaseModel):
    id: uuid.UUID | None = None
    rule_code: str
    category: str
    severity: SafetySeverity
    message: str
    medicine_ids: list[uuid.UUID]
    evidence: SafetyEvidenceResponse
    action: str
    status: AlertStatus = AlertStatus.OPEN
    acknowledged_at: datetime | None = None


class MedicationSafetyResponse(BaseModel):
    patient_id: uuid.UUID
    checked_at: datetime
    alerts: list[MedicationAlertItemResponse]
    disclaimer: str = (
        "This screening is limited to configured rules and is not a clinical assessment. "
        "Do not start, stop, or change any medication without consulting a qualified clinician or pharmacist."
    )


class MedicationAdherenceBreakdown(BaseModel):
    medication_id: uuid.UUID
    medication_name: str
    scheduled_doses: int
    taken_doses: int
    missed_doses: int
    skipped_doses: int
    snoozed_doses: int
    adherence_rate_percent: float | None


class AdherenceReportResponse(BaseModel):
    patient_id: uuid.UUID
    start_date: date
    end_date: date
    scheduled_doses: int
    confirmed_taken_doses: int
    missed_doses: int
    skipped_doses: int
    snoozed_doses: int
    on_time_adherence_percent: float | None
    average_confirmation_delay_minutes: float | None
    medications: list[MedicationAdherenceBreakdown]
    missed_dose_patterns: list[str] = Field(default_factory=list)
    limitations: str = (
        "Measures recorded medication-taking behaviour only; does not prove clinical effectiveness. "
        "Clinician-instructed skipped doses are tracked separately from missed doses."
    )


class AdverseEventCreateRequest(BaseModel):
    medication_ids: list[uuid.UUID] = Field(default_factory=list)
    symptoms: str = Field(min_length=2, max_length=2000)
    onset_at: datetime | None = None
    severity: AdverseSeverity = AdverseSeverity.MILD
    recent_med_change: bool = False
    context_note: str | None = Field(default=None, max_length=1000)


class AdverseEventResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    patient_id: uuid.UUID
    medication_ids: list[str]
    symptoms: str
    onset_at: datetime | None
    reported_at: datetime
    reporter_id: uuid.UUID | None
    reporter_role: str
    escalation_status: EscalationStatus
    severity: AdverseSeverity = AdverseSeverity.MILD
    recent_med_change: bool = False
    context_note: str | None = None
    pvpi_reference_url: str = "https://ipc.gov.in/PvPI/about.html"


class MedicationAuditItemResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    actor_role: str
    action: str
    entity_id: uuid.UUID
    before_snapshot: dict | None = None
    after_snapshot: dict | None = None
    created_at: datetime


class MedicationReconciliationResponse(BaseModel):
    patient_id: uuid.UUID
    total_active_medications: int
    prescribed_count: int
    otc_count: int
    supplement_count: int
    prn_count: int
    changes: list[MedicationAuditItemResponse]
