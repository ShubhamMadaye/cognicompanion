"""
CogniCompanion — Timeline Router
=====================================
Medications, Routines, Events, and unified Timeline view.
"""

import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.domains.auth.dependencies import (
    get_current_caregiver,
    get_current_user,
    require_role,
    verify_caregiver_patient_access,
    verify_patient_self_or_caregiver_access,
)
from app.domains.patients.models import User, UserRole
from app.domains.timeline.catalog_seed import seed_medicine_catalog
from app.domains.timeline.models import AlertStatus, DoseEventType, MedicationAlert
from app.domains.timeline.safety_engine import MedicationSafetyEngine
from app.domains.timeline.schemas import (
    AdherenceLogResponse,
    AdherenceReportResponse,
    AdverseEventCreateRequest,
    AdverseEventResponse,
    CreateEventRequest,
    CreateMedicationRequest,
    CreateRoutineRequest,
    DoseEventRequest,
    EventResponse,
    LogMedicationRequest,
    MedicationAlertItemResponse,
    MedicationReconciliationResponse,
    MedicationResponse,
    MedicationSafetyResponse,
    MedicationScheduleCreate,
    MedicationScheduleResponse,
    MedicineCatalogPageResponse,
    MedicineCatalogResponse,
    RoutineResponse,
    SafetyEvidenceResponse,
    TimelineEntryResponse,
    UpdateEventRequest,
    UpdateMedicationRequest,
    UpdateRoutineRequest,
)
from app.domains.timeline.service import (
    AdherenceReportService,
    AdverseEventService,
    CatalogService,
    EventService,
    MedicationService,
    ReconciliationService,
    RoutineService,
    TimelineService,
)

router = APIRouter(tags=["Timeline"])


# ─────────────────────────────────────────────────────────────────────────────
# MEDICATIONS
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/patients/{patient_id}/medications",
    response_model=MedicationResponse,
    status_code=201,
    summary="Add a medication",
)
async def create_medication(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    body: CreateMedicationRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> MedicationResponse:
    service = MedicationService(db)
    med = await service.create(patient_id, body, actor=current_user)
    return MedicationResponse.model_validate(med)


@router.get(
    "/medications/catalog",
    response_model=MedicineCatalogPageResponse,
    summary="Browse curated medicine catalogue",
)
async def list_medicine_catalog(
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(get_current_user)],
    q: str | None = Query(default=None, description="Search by generic name"),
    clinical_area: str | None = Query(default=None, description="Filter by clinical area"),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> MedicineCatalogPageResponse:
    service = CatalogService(db)
    items, total = await service.list_catalog(
        q=q, clinical_area=clinical_area, limit=limit, offset=offset
    )
    return MedicineCatalogPageResponse(
        items=[MedicineCatalogResponse.model_validate(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/medications/catalog/seed",
    summary="Seed the curated 25-medicine catalogue (Admin only)",
)
async def seed_catalog_endpoint(
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(require_role(UserRole.ADMIN))],
) -> dict:
    inserted = await seed_medicine_catalog(db)
    return {"inserted": inserted}


@router.get(
    "/patients/{patient_id}/medications",
    response_model=list[MedicationResponse],
    summary="List active medications",
)
async def list_medications(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[MedicationResponse]:
    service = MedicationService(db)
    meds = await service.list_active(patient_id)
    return [MedicationResponse.model_validate(m) for m in meds]


@router.patch(
    "/patients/{patient_id}/medications/{medication_id}",
    response_model=MedicationResponse,
    summary="Update a medication",
)
async def update_medication(
    patient_id: Annotated[uuid.UUID, Depends(verify_caregiver_patient_access)],
    medication_id: uuid.UUID,
    body: UpdateMedicationRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_caregiver)],
) -> MedicationResponse:
    service = MedicationService(db)
    med = await service.update(patient_id, medication_id, body, actor=current_user)
    return MedicationResponse.model_validate(med)


@router.get(
    "/patients/{patient_id}/medication-changes",
    response_model=MedicationReconciliationResponse,
    summary="Retrieve medication reconciliation summary and audit change history",
)
async def get_medication_changes(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MedicationReconciliationResponse:
    return await ReconciliationService(db).get_changes(patient_id)


@router.post(
    "/patients/{patient_id}/medications/{medication_id}/log",
    response_model=AdherenceLogResponse,
    status_code=201,
    summary="Log medication adherence",
)
async def log_medication(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    medication_id: uuid.UUID,
    body: LogMedicationRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> AdherenceLogResponse:
    """
    Record whether a medication was taken. One entry per medication per day.
    Publishes MedicationTakenEvent when taken=True.
    """
    service = MedicationService(db)
    log, _ = await service.log_adherence(patient_id, medication_id, body, current_user)
    return AdherenceLogResponse.model_validate(log)


@router.post(
    "/patients/{patient_id}/medications/{medication_id}/schedules",
    response_model=MedicationScheduleResponse,
    status_code=201,
    summary="Add a prescribed dose schedule for a medication",
)
async def add_medication_schedule(
    patient_id: Annotated[uuid.UUID, Depends(verify_caregiver_patient_access)],
    medication_id: uuid.UUID,
    body: MedicationScheduleCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(get_current_caregiver)],
) -> MedicationScheduleResponse:
    service = MedicationService(db)
    sched = await service.add_schedule(patient_id, medication_id, body)
    return MedicationScheduleResponse.model_validate(sched)


@router.get(
    "/patients/{patient_id}/medications/{medication_id}/schedules",
    response_model=list[MedicationScheduleResponse],
    summary="List schedules for a medication",
)
async def list_medication_schedules(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    medication_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[MedicationScheduleResponse]:
    service = MedicationService(db)
    scheds = await service.list_schedules(patient_id, medication_id)
    return [MedicationScheduleResponse.model_validate(s) for s in scheds]


@router.get(
    "/patients/{patient_id}/medication-schedule",
    response_model=list[TimelineEntryResponse],
    summary="Retrieve scheduled medication doses for a day",
)
async def get_patient_medication_schedule(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
    day: str | None = Query(default=None, description="Date (YYYY-MM-DD). Defaults to today."),
) -> list[TimelineEntryResponse]:
    target_day = date.fromisoformat(day) if day else date.today()
    entries = await TimelineService(db).get_day_timeline(patient_id, target_day)
    return [e for e in entries if e.kind == "medication"]


@router.post(
    "/medication-doses/{schedule_id}/events",
    response_model=AdherenceLogResponse,
    status_code=201,
    summary="Record taken, snoozed, skipped, or missed event for a scheduled dose",
)
async def record_dose_event(
    schedule_id: uuid.UUID,
    body: DoseEventRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> AdherenceLogResponse:
    service = MedicationService(db)
    sched, med = await service.get_schedule_with_medication(schedule_id)
    await verify_patient_self_or_caregiver_access(
        patient_id=med.patient_id,
        current_user=current_user,
        db=db,
    )
    target_date = body.log_date or date.today()
    log_req = LogMedicationRequest(
        log_date=target_date,
        taken=(body.event_type == DoseEventType.TAKEN),
        taken_at=body.event_timestamp,
        notes=body.notes,
        schedule_id=sched.id,
        client_event_id=body.client_event_id,
        event_type=body.event_type,
        scheduled_timestamp=body.scheduled_timestamp,
        skip_reason=body.skip_reason,
        event_source=body.event_source,
    )
    log, _ = await service.log_adherence(med.patient_id, med.id, log_req, current_user)
    return AdherenceLogResponse.model_validate(log)


@router.get(
    "/patients/{patient_id}/adherence-report",
    response_model=AdherenceReportResponse,
    summary="Retrieve medication adherence summary report",
)
async def get_adherence_report(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
) -> AdherenceReportResponse:
    end = end_date or date.today()
    start = start_date or (end - timedelta(days=6))
    return await AdherenceReportService(db).build_report(patient_id, start, end)


@router.post(
    "/patients/{patient_id}/adverse-events",
    response_model=AdverseEventResponse,
    status_code=201,
    summary="Record a user-reported adverse symptom",
)
async def create_adverse_event(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    body: AdverseEventCreateRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> AdverseEventResponse:
    report = await AdverseEventService(db).create(patient_id, body, current_user)
    return AdverseEventResponse.model_validate(report)


@router.get(
    "/patients/{patient_id}/adverse-events",
    response_model=list[AdverseEventResponse],
    summary="List adverse-event reports for a patient",
)
async def list_adverse_events(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[AdverseEventResponse]:
    reports = await AdverseEventService(db).list_for_patient(patient_id)
    return [AdverseEventResponse.model_validate(r) for r in reports]


@router.get(
    "/patients/{patient_id}/medication-safety",
    response_model=MedicationSafetyResponse,
    summary="Run deterministic medication safety checks for a patient",
)
async def get_patient_medication_safety(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MedicationSafetyResponse:
    return await MedicationSafetyEngine(db).evaluate_patient(patient_id)


@router.post(
    "/patients/{patient_id}/medication-safety/{alert_id}/acknowledge",
    response_model=MedicationAlertItemResponse,
    summary="Acknowledge a medication safety alert (Caregiver)",
)
async def acknowledge_medication_alert(
    patient_id: Annotated[uuid.UUID, Depends(verify_caregiver_patient_access)],
    alert_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    caregiver: Annotated[User, Depends(get_current_caregiver)],
) -> MedicationAlertItemResponse:
    res = await db.execute(
        select(MedicationAlert).where(
            MedicationAlert.id == alert_id,
            MedicationAlert.patient_id == patient_id,
        )
    )
    alert = res.scalar_one_or_none()
    if not alert:
        raise NotFoundError("MedicationAlert")
    alert.status = AlertStatus.ACKNOWLEDGED
    alert.acknowledged_by = caregiver.id
    alert.acknowledged_at = datetime.now(timezone.utc)
    await db.flush()
    return MedicationAlertItemResponse(
        id=alert.id,
        rule_code=alert.rule_code,
        category=alert.category,
        severity=alert.severity,
        message=alert.message,
        medicine_ids=[uuid.UUID(mid) for mid in alert.affected_medication_ids],
        evidence=SafetyEvidenceResponse(
            source_title=alert.evidence_snapshot.get("source_title", "Configured rule"),
            source_url=alert.evidence_snapshot.get("source_url"),
            rule_version=alert.evidence_snapshot.get("rule_version", "1.0"),
            source_verified=bool(alert.evidence_snapshot.get("source_verified", False)),
            review_status=alert.evidence_snapshot.get("review_status", "unreviewed"),
        ),
        action=alert.evidence_snapshot.get(
            "action",
            "Discuss this with a doctor or pharmacist. Do not change medication based on this alert.",
        ),
        status=alert.status,
        acknowledged_at=alert.acknowledged_at,
    )


# ─────────────────────────────────────────────────────────────────────────────
# ROUTINES
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/patients/{patient_id}/routines",
    response_model=RoutineResponse,
    status_code=201,
    summary="Create a daily routine",
)
async def create_routine(
    patient_id: Annotated[uuid.UUID, Depends(verify_caregiver_patient_access)],
    body: CreateRoutineRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(get_current_caregiver)],
) -> RoutineResponse:
    service = RoutineService(db)
    routine = await service.create(patient_id, body)
    return RoutineResponse.model_validate(routine)


@router.get(
    "/patients/{patient_id}/routines",
    response_model=list[RoutineResponse],
    summary="List active daily routines",
)
async def list_routines(
    patient_id: Annotated[uuid.UUID, Depends(verify_caregiver_patient_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[RoutineResponse]:
    service = RoutineService(db)
    routines = await service.list_active(patient_id)
    return [RoutineResponse.model_validate(r) for r in routines]


@router.patch(
    "/patients/{patient_id}/routines/{routine_id}",
    response_model=RoutineResponse,
    summary="Update a routine",
)
async def update_routine(
    patient_id: Annotated[uuid.UUID, Depends(verify_caregiver_patient_access)],
    routine_id: uuid.UUID,
    body: UpdateRoutineRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(get_current_caregiver)],
) -> RoutineResponse:
    service = RoutineService(db)
    routine = await service.update(patient_id, routine_id, body)
    return RoutineResponse.model_validate(routine)


# ─────────────────────────────────────────────────────────────────────────────
# EVENTS
# ─────────────────────────────────────────────────────────────────────────────

@router.post(
    "/patients/{patient_id}/events",
    response_model=EventResponse,
    status_code=201,
    summary="Create a timeline event",
)
async def create_event(
    patient_id: Annotated[uuid.UUID, Depends(verify_caregiver_patient_access)],
    body: CreateEventRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EventResponse:
    service = EventService(db)
    event = await service.create(patient_id, body, current_user)
    return EventResponse.model_validate(event)


@router.get(
    "/patients/{patient_id}/events",
    response_model=list[EventResponse],
    summary="List events",
)
async def list_events(
    patient_id: Annotated[uuid.UUID, Depends(verify_caregiver_patient_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
    start_date: str | None = Query(default=None, description="YYYY-MM-DD"),
    end_date: str | None = Query(default=None, description="YYYY-MM-DD"),
    limit: int = Query(default=50, le=200),
) -> list[EventResponse]:
    service = EventService(db)
    events = await service.list_events(
        patient_id,
        start_date=date.fromisoformat(start_date) if start_date else None,
        end_date=date.fromisoformat(end_date) if end_date else None,
        limit=limit,
    )
    return [EventResponse.model_validate(e) for e in events]


@router.patch(
    "/patients/{patient_id}/events/{event_id}",
    response_model=EventResponse,
    summary="Update an event",
)
async def update_event(
    patient_id: Annotated[uuid.UUID, Depends(verify_caregiver_patient_access)],
    event_id: uuid.UUID,
    body: UpdateEventRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(get_current_caregiver)],
) -> EventResponse:
    service = EventService(db)
    event = await service.update(patient_id, event_id, body)
    return EventResponse.model_validate(event)


@router.delete(
    "/patients/{patient_id}/events/{event_id}",
    status_code=204,
    summary="Delete an event",
)
async def delete_event(
    patient_id: Annotated[uuid.UUID, Depends(verify_caregiver_patient_access)],
    event_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(get_current_caregiver)],
) -> None:
    service = EventService(db)
    await service.delete(patient_id, event_id)


# ─────────────────────────────────────────────────────────────────────────────
# UNIFIED TIMELINE VIEW
# ─────────────────────────────────────────────────────────────────────────────

@router.get(
    "/patients/{patient_id}/timeline",
    response_model=list[TimelineEntryResponse],
    summary="Get unified day timeline (routines + meds + events)",
)
async def get_timeline(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
    day: str = Query(
        default=None,
        description="Date to view (YYYY-MM-DD). Defaults to today.",
    ),
) -> list[TimelineEntryResponse]:
    """
    Returns a chronological, unified view of everything scheduled for the day:
    - Routines active on this day of the week
    - Medications (with today's adherence status)
    - Timeline events

    This is the primary endpoint for the **patient's home screen day-view**.
    """
    target_day = date.fromisoformat(day) if day else date.today()
    service = TimelineService(db)
    return await service.get_day_timeline(patient_id, target_day)


# ─────────────────────────────────────────────────────────────────────────────
# OFFLINE SYNCHRONIZATION
# ─────────────────────────────────────────────────────────────────────────────

from app.domains.timeline.offline_sync import (
    BatchSyncRequest,
    BatchSyncResponse,
    OfflineSyncService,
)


@router.post(
    "/patients/{patient_id}/sync",
    response_model=BatchSyncResponse,
    summary="Synchronize offline events in batch with client idempotency",
)
async def sync_offline_events(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    body: BatchSyncRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> BatchSyncResponse:
    """
    Synchronizes structured offline actions (game sessions, medication logs, routine check-ins)
    recorded while the device was disconnected.

    Guarantees idempotency via `client_event_id` so retried requests never cause duplicates.
    Automatically refreshes daily performance statistics and CPI metrics for affected dates.
    """
    service = OfflineSyncService(db)
    return await service.sync_batch(patient_id, body.events)
