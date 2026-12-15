"""
CogniCompanion — Timeline Domain Service
==========================================
Business logic for Medications, Routines, Events, and the combined timeline.
"""

import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Sequence

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ConflictError, NotFoundError
from app.domains.memories.models import Memory, MemoryType
from app.domains.timeline.models import (
    AdverseEventReport,
    AlertStatus,
    DoseEventType,
    Event,
    Medication,
    MedicationAdherenceLog,
    MedicationAlert,
    MedicationAuditLog,
    MedicationSchedule,
    MedicineCatalog,
    ReviewStatus,
    Routine,
)
from app.domains.timeline.schemas import (
    AdherenceReportResponse,
    AdverseEventCreateRequest,
    CreateEventRequest,
    CreateMedicationRequest,
    CreateRoutineRequest,
    DoseEventRequest,
    LogMedicationRequest,
    MedicationAdherenceBreakdown,
    MedicationAlertItemResponse,
    MedicationAuditItemResponse,
    MedicationReconciliationResponse,
    MedicationSafetyResponse,
    MedicationScheduleCreate,
    SafetyEvidenceResponse,
    TimelineEntryResponse,
    UpdateEventRequest,
    UpdateMedicationRequest,
    UpdateRoutineRequest,
)
from app.domains.patients.models import User
from app.events.bus import MedicationTakenEvent, event_bus


# ── Medications ───────────────────────────────────────────────────────────────

class MedicationService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    def _med_snapshot(self, med: Medication) -> dict:
        return {
            "name": med.name,
            "dosage": med.dosage,
            "frequency": med.frequency.value if hasattr(med.frequency, "value") else str(med.frequency),
            "timing": med.timing.value if hasattr(med.timing, "value") else str(med.timing),
            "medication_type": med.medication_type,
            "is_prn": med.is_prn,
            "paused_until": med.paused_until.isoformat() if med.paused_until else None,
            "is_active": med.is_active,
        }

    async def _write_audit(
        self,
        patient_id: uuid.UUID,
        actor: User | None,
        action: str,
        entity_id: uuid.UUID,
        before: dict | None,
        after: dict | None,
    ) -> None:
        self._db.add(
            MedicationAuditLog(
                patient_id=patient_id,
                actor_id=actor.id if actor else None,
                actor_role=actor.role.value if actor else "SYSTEM",
                action=action,
                entity_id=entity_id,
                before_snapshot=before,
                after_snapshot=after,
            )
        )

    async def create(
        self,
        patient_id: uuid.UUID,
        data: CreateMedicationRequest,
        actor: User | None = None,
    ) -> Medication:
        if data.catalog_id is not None:
            cat_res = await self._db.execute(
                select(MedicineCatalog).where(MedicineCatalog.id == data.catalog_id)
            )
            if not cat_res.scalar_one_or_none():
                raise NotFoundError("MedicineCatalog")

        med = Medication(
            patient_id=patient_id,
            catalog_id=data.catalog_id,
            name=data.name,
            dosage=data.dosage,
            dose_unit=data.dose_unit,
            frequency=data.frequency,
            timing=data.timing,
            scheduled_time=data.scheduled_time,
            start_date=data.start_date,
            end_date=data.end_date,
            notes=data.notes,
            prescribed_by=data.prescribed_by,
            indication=data.indication,
            instructions=data.instructions,
            entry_provenance=data.entry_provenance,
            verification_status="unverified",
            medication_type=data.medication_type,
            is_prn=data.is_prn,
            paused_until=data.paused_until,
        )
        self._db.add(med)
        await self._db.flush()

        if data.schedules:
            for sched in data.schedules:
                self._db.add(
                    MedicationSchedule(
                        medication_id=med.id,
                        scheduled_time=sched.scheduled_time,
                        dose_amount=sched.dose_amount,
                        days_of_week=sched.days_of_week,
                        timing_label=sched.timing_label,
                        timezone_name=sched.timezone_name,
                    )
                )
            await self._db.flush()

        await self._write_audit(
            patient_id=patient_id,
            actor=actor,
            action="med_added",
            entity_id=med.id,
            before=None,
            after=self._med_snapshot(med),
        )
        await self._db.flush()

        return await self.get(patient_id, med.id)

    async def list_active(self, patient_id: uuid.UUID) -> Sequence[Medication]:
        result = await self._db.execute(
            select(Medication)
            .options(selectinload(Medication.schedules))
            .where(Medication.patient_id == patient_id, Medication.is_active == True)  # noqa: E712
            .order_by(Medication.name)
        )
        return result.scalars().all()

    async def get(
        self, patient_id: uuid.UUID, medication_id: uuid.UUID
    ) -> Medication:
        result = await self._db.execute(
            select(Medication)
            .options(selectinload(Medication.schedules))
            .where(
                Medication.id == medication_id,
                Medication.patient_id == patient_id,
            )
        )
        med = result.scalar_one_or_none()
        if not med:
            raise NotFoundError("Medication")
        return med

    async def update(
        self,
        patient_id: uuid.UUID,
        medication_id: uuid.UUID,
        data: UpdateMedicationRequest,
        actor: User | None = None,
    ) -> Medication:
        med = await self.get(patient_id, medication_id)
        before = self._med_snapshot(med)
        for field, value in data.model_dump(exclude_none=True).items():
            setattr(med, field, value)
        after = self._med_snapshot(med)
        action = "med_paused" if (data.paused_until is not None or data.is_active is False) else "med_updated"
        await self._write_audit(
            patient_id=patient_id,
            actor=actor,
            action=action,
            entity_id=med.id,
            before=before,
            after=after,
        )
        await self._db.flush()
        return await self.get(patient_id, medication_id)

    async def add_schedule(
        self,
        patient_id: uuid.UUID,
        medication_id: uuid.UUID,
        data: MedicationScheduleCreate,
    ) -> MedicationSchedule:
        await self.get(patient_id, medication_id)
        sched = MedicationSchedule(
            medication_id=medication_id,
            scheduled_time=data.scheduled_time,
            dose_amount=data.dose_amount,
            days_of_week=data.days_of_week,
            timing_label=data.timing_label,
            timezone_name=data.timezone_name,
        )
        self._db.add(sched)
        await self._db.flush()
        return sched

    async def list_schedules(
        self, patient_id: uuid.UUID, medication_id: uuid.UUID
    ) -> Sequence[MedicationSchedule]:
        await self.get(patient_id, medication_id)
        res = await self._db.execute(
            select(MedicationSchedule)
            .where(
                MedicationSchedule.medication_id == medication_id,
                MedicationSchedule.is_active == True,  # noqa: E712
            )
            .order_by(MedicationSchedule.scheduled_time)
        )
        return res.scalars().all()

    async def get_schedule_with_medication(
        self, schedule_id: uuid.UUID
    ) -> tuple[MedicationSchedule, Medication]:
        res = await self._db.execute(
            select(MedicationSchedule, Medication)
            .join(Medication, MedicationSchedule.medication_id == Medication.id)
            .where(MedicationSchedule.id == schedule_id)
        )
        row = res.first()
        if not row:
            raise NotFoundError("MedicationSchedule")
        return row[0], row[1]

    async def log_adherence(
        self,
        patient_id: uuid.UUID,
        medication_id: uuid.UUID,
        data: LogMedicationRequest,
        confirmed_by: User,
    ) -> tuple[MedicationAdherenceLog, bool]:
        """Returns (log, created_new) to support idempotent client_event_id retries."""
        await self.get(patient_id, medication_id)

        # 1. Idempotency by client_event_id
        if data.client_event_id is not None:
            dup_res = await self._db.execute(
                select(MedicationAdherenceLog).where(
                    MedicationAdherenceLog.client_event_id == data.client_event_id
                )
            )
            existing_by_client = dup_res.scalar_one_or_none()
            if existing_by_client:
                return existing_by_client, False

        if data.schedule_id is not None:
            sched_res = await self._db.execute(
                select(MedicationSchedule).where(
                    MedicationSchedule.id == data.schedule_id,
                    MedicationSchedule.medication_id == medication_id,
                )
            )
            if not sched_res.scalar_one_or_none():
                raise NotFoundError("MedicationSchedule")

        # 2. Check existing log for (medication_id, schedule_id, log_date)
        filters = [
            MedicationAdherenceLog.medication_id == medication_id,
            MedicationAdherenceLog.log_date == data.log_date,
        ]
        if data.schedule_id is not None:
            filters.append(MedicationAdherenceLog.schedule_id == data.schedule_id)
        else:
            filters.append(MedicationAdherenceLog.schedule_id.is_(None))

        existing_res = await self._db.execute(select(MedicationAdherenceLog).where(*filters))
        existing = existing_res.scalar_one_or_none()

        event_type = data.event_type or (
            DoseEventType.TAKEN if data.taken else DoseEventType.MISSED
        )
        # Snoozed doses must never be counted as taken
        is_taken = event_type == DoseEventType.TAKEN

        if existing:
            # Allow transition from snoozed/missed -> taken/skipped, otherwise reject duplicate
            if existing.event_type == DoseEventType.SNOOZED and event_type in {
                DoseEventType.TAKEN,
                DoseEventType.SKIPPED,
                DoseEventType.MISSED,
            }:
                existing.event_type = event_type
                existing.taken = is_taken
                existing.taken_at = data.taken_at if is_taken else None
                existing.event_timestamp = data.taken_at or datetime.now(timezone.utc)
                existing.skip_reason = data.skip_reason
                existing.notes = data.notes or existing.notes
                existing.client_event_id = data.client_event_id or existing.client_event_id
                await self._db.flush()
                return existing, False
            raise ConflictError("Adherence log already exists for this dose and date")

        occurrence_key = f"{data.schedule_id or 'default'}:{data.log_date.isoformat()}"
        now_utc = datetime.now(timezone.utc)

        log = MedicationAdherenceLog(
            medication_id=medication_id,
            schedule_id=data.schedule_id,
            client_event_id=data.client_event_id,
            dose_occurrence_key=occurrence_key,
            log_date=data.log_date,
            taken=is_taken,
            event_type=event_type,
            scheduled_timestamp=data.scheduled_timestamp,
            taken_at=(data.taken_at or now_utc) if is_taken else None,
            event_timestamp=data.taken_at or now_utc,
            skip_reason=data.skip_reason,
            event_source=data.event_source,
            confirmed_by=confirmed_by.id,
            notes=data.notes,
        )
        self._db.add(log)
        await self._db.flush()

        if is_taken:
            await event_bus.publish(
                MedicationTakenEvent(
                    adherence_log_id=str(log.id),
                    medication_id=str(medication_id),
                    patient_id=str(patient_id),
                )
            )
        return log, True


# ── Routines ──────────────────────────────────────────────────────────────────

class RoutineService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def create(
        self, patient_id: uuid.UUID, data: CreateRoutineRequest
    ) -> Routine:
        routine = Routine(
            patient_id=patient_id,
            title=data.title,
            description=data.description,
            category=data.category,
            scheduled_time=data.scheduled_time,
            days_of_week=data.days_of_week,
            icon_emoji=data.icon_emoji,
        )
        self._db.add(routine)
        await self._db.flush()
        return routine

    async def list_active(self, patient_id: uuid.UUID) -> Sequence[Routine]:
        result = await self._db.execute(
            select(Routine)
            .where(Routine.patient_id == patient_id, Routine.is_active == True)  # noqa: E712
            .order_by(Routine.scheduled_time)
        )
        return result.scalars().all()

    async def get(
        self, patient_id: uuid.UUID, routine_id: uuid.UUID
    ) -> Routine:
        result = await self._db.execute(
            select(Routine).where(
                Routine.id == routine_id, Routine.patient_id == patient_id
            )
        )
        routine = result.scalar_one_or_none()
        if not routine:
            raise NotFoundError("Routine")
        return routine

    async def update(
        self,
        patient_id: uuid.UUID,
        routine_id: uuid.UUID,
        data: UpdateRoutineRequest,
    ) -> Routine:
        routine = await self.get(patient_id, routine_id)
        for field, value in data.model_dump(exclude_none=True).items():
            setattr(routine, field, value)
        await self._db.flush()
        return routine


# ── Events ────────────────────────────────────────────────────────────────────

class EventService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def create(
        self,
        patient_id: uuid.UUID,
        data: CreateEventRequest,
        created_by: User,
    ) -> Event:
        event = Event(
            patient_id=patient_id,
            created_by=created_by.id,
            event_type=data.event_type,
            title=data.title,
            description=data.description,
            location=data.location,
            start_time=data.start_time,
            end_time=data.end_time,
            icon_emoji=data.icon_emoji,
            linked_memory_id=data.linked_memory_id,
        )
        self._db.add(event)
        await self._db.flush()
        return event

    async def list_events(
        self,
        patient_id: uuid.UUID,
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = 50,
    ) -> Sequence[Event]:
        query = select(Event).where(Event.patient_id == patient_id)
        if start_date:
            query = query.where(Event.start_time >= datetime(start_date.year, start_date.month, start_date.day))
        if end_date:
            import datetime as dt
            end_dt = datetime(end_date.year, end_date.month, end_date.day, 23, 59, 59)
            query = query.where(Event.start_time <= end_dt)
        query = query.order_by(Event.start_time.desc()).limit(limit)
        result = await self._db.execute(query)
        return result.scalars().all()

    async def get(
        self, patient_id: uuid.UUID, event_id: uuid.UUID
    ) -> Event:
        result = await self._db.execute(
            select(Event).where(Event.id == event_id, Event.patient_id == patient_id)
        )
        event = result.scalar_one_or_none()
        if not event:
            raise NotFoundError("Event")
        return event

    async def update(
        self,
        patient_id: uuid.UUID,
        event_id: uuid.UUID,
        data: UpdateEventRequest,
    ) -> Event:
        event = await self.get(patient_id, event_id)
        for field, value in data.model_dump(exclude_none=True).items():
            setattr(event, field, value)
        await self._db.flush()
        return event

    async def delete(self, patient_id: uuid.UUID, event_id: uuid.UUID) -> None:
        event = await self.get(patient_id, event_id)
        await self._db.delete(event)


# ── Combined Timeline View ────────────────────────────────────────────────────

class TimelineService:
    """
    Assembles a unified day view from multiple domain tables.
    Returns entries sorted chronologically for display in the Flutter day-view widget.
    """

    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._med_svc = MedicationService(db)
        self._routine_svc = RoutineService(db)
        self._event_svc = EventService(db)

    async def get_day_timeline(
        self,
        patient_id: uuid.UUID,
        day: date,
    ) -> list[TimelineEntryResponse]:
        """
        Returns all timeline items for a given day:
        - Routines active on this day of week
        - Medications (active, with adherence status)
        - Events starting on this day
        """
        entries: list[TimelineEntryResponse] = []

        # Day-of-week bitmask: Monday=0→bit 1, ..., Sunday=6→bit 64
        dow_bit = 1 << day.weekday()

        # Routines
        routines = await self._routine_svc.list_active(patient_id)
        for r in routines:
            if r.days_of_week & dow_bit:
                ts = datetime.combine(day, r.scheduled_time, tzinfo=timezone.utc)
                entries.append(
                    TimelineEntryResponse(
                        kind="routine",
                        id=r.id,
                        title=r.title,
                        description=r.description,
                        icon_emoji=r.icon_emoji or "📋",
                        timestamp=ts,
                        display_time=r.scheduled_time.strftime("%H:%M"),
                        metadata={"category": r.category.value},
                    )
                )

        # Medications (expand MedicationSchedule rows when present, else fallback to Medication.scheduled_time)
        medications = await self._med_svc.list_active(patient_id)
        for m in medications:
            if m.is_prn:
                continue  # As-needed (PRN) medicines are kept separate from scheduled reminders
            if m.paused_until and m.paused_until >= day:
                continue
            if m.start_date and m.start_date > day:
                continue
            if m.end_date and m.end_date < day:
                continue

            active_schedules = [
                s for s in (m.schedules or []) if s.is_active and (s.days_of_week & dow_bit)
            ]

            if active_schedules:
                for sched in active_schedules:
                    ts = datetime.combine(day, sched.scheduled_time, tzinfo=timezone.utc)
                    log_result = await self._db.execute(
                        select(MedicationAdherenceLog).where(
                            MedicationAdherenceLog.medication_id == m.id,
                            MedicationAdherenceLog.schedule_id == sched.id,
                            MedicationAdherenceLog.log_date == day,
                        )
                    )
                    log = log_result.scalar_one_or_none()
                    entries.append(
                        TimelineEntryResponse(
                            kind="medication",
                            id=m.id,
                            title=m.name,
                            description=sched.dose_amount or m.dosage,
                            icon_emoji="💊",
                            timestamp=ts,
                            display_time=sched.scheduled_time.strftime("%H:%M"),
                            metadata={
                                "medication_id": str(m.id),
                                "schedule_id": str(sched.id),
                                "frequency": m.frequency.value,
                                "timing": sched.timing_label.value,
                                "taken": log.taken if log else None,
                                "event_type": log.event_type.value if log else None,
                                "taken_at": log.taken_at.isoformat() if log and log.taken_at else None,
                                "entry_provenance": m.entry_provenance,
                            },
                        )
                    )
            else:
                sched_time = m.scheduled_time or datetime.now(timezone.utc).replace(hour=8, minute=0, second=0, microsecond=0).time()
                ts = datetime.combine(day, sched_time, tzinfo=timezone.utc)
                log_result = await self._db.execute(
                    select(MedicationAdherenceLog).where(
                        MedicationAdherenceLog.medication_id == m.id,
                        MedicationAdherenceLog.schedule_id.is_(None),
                        MedicationAdherenceLog.log_date == day,
                    )
                )
                log = log_result.scalar_one_or_none()
                entries.append(
                    TimelineEntryResponse(
                        kind="medication",
                        id=m.id,
                        title=m.name,
                        description=m.dosage,
                        icon_emoji="💊",
                        timestamp=ts,
                        display_time=sched_time.strftime("%H:%M"),
                        metadata={
                            "medication_id": str(m.id),
                            "schedule_id": None,
                            "frequency": m.frequency.value,
                            "timing": m.timing.value,
                            "taken": log.taken if log else None,
                            "event_type": log.event_type.value if log else None,
                            "taken_at": log.taken_at.isoformat() if log and log.taken_at else None,
                            "entry_provenance": m.entry_provenance,
                        },
                    )
                )

        # Events
        events = await self._event_svc.list_events(
            patient_id, start_date=day, end_date=day
        )
        for e in events:
            entries.append(
                TimelineEntryResponse(
                    kind="event",
                    id=e.id,
                    title=e.title,
                    description=e.description,
                    icon_emoji=e.icon_emoji or "📅",
                    timestamp=e.start_time,
                    display_time=e.start_time.strftime("%H:%M"),
                    metadata={
                        "event_type": e.event_type.value,
                        "location": e.location,
                        "end_time": e.end_time.isoformat() if e.end_time else None,
                        "linked_memory_id": str(e.linked_memory_id) if e.linked_memory_id else None,
                    },
                )
            )

        # Event-type memories (VISIT, OUTING, APPOINTMENT) for this day.
        # Memories are stored independently; they surface here as read-only cards.
        # Contextual/chronological timelines are built dynamically by the voice
        # interface in Phase 3+ — not by creating duplicate Event rows.
        _EVENT_MEMORY_TYPES = {MemoryType.VISIT, MemoryType.OUTING, MemoryType.APPOINTMENT}
        memory_result = await self._db.execute(
            select(Memory)
            .where(
                Memory.patient_id == patient_id,
                Memory.event_date == day,
                Memory.memory_type.in_(_EVENT_MEMORY_TYPES),
            )
            .order_by(Memory.created_at)
        )
        for mem in memory_result.scalars().all():
            _MEMORY_ICONS: dict[MemoryType, str] = {
                MemoryType.VISIT: "👥",
                MemoryType.OUTING: "🚶",
                MemoryType.APPOINTMENT: "🏥",
            }
            ts = datetime(
                day.year, day.month, day.day,
                tzinfo=timezone.utc,
            )
            entries.append(
                TimelineEntryResponse(
                    kind="memory",
                    id=mem.id,
                    title=mem.title,
                    description=mem.description,
                    icon_emoji=_MEMORY_ICONS.get(mem.memory_type, "📝"),
                    timestamp=ts,
                    display_time="All day",
                    metadata={
                        "memory_type": mem.memory_type.value,
                        "is_significant": mem.is_significant,
                        "location": mem.location,
                    },
                )
            )

        # Sort chronologically
        entries.sort(key=lambda x: x.timestamp)
        return entries


# ── Catalogue, Adherence Report & Adverse Events ──────────────────────────────

class CatalogService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list_catalog(
        self,
        q: str | None = None,
        clinical_area: str | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> tuple[Sequence[MedicineCatalog], int]:
        stmt = select(MedicineCatalog).options(selectinload(MedicineCatalog.source)).where(
            MedicineCatalog.is_active == True  # noqa: E712
        )
        count_stmt = select(func.count(MedicineCatalog.id)).where(
            MedicineCatalog.is_active == True  # noqa: E712
        )
        if q:
            like = f"%{q.strip()}%"
            stmt = stmt.where(MedicineCatalog.generic_name.ilike(like))
            count_stmt = count_stmt.where(MedicineCatalog.generic_name.ilike(like))
        if clinical_area:
            stmt = stmt.where(MedicineCatalog.clinical_area == clinical_area)
            count_stmt = count_stmt.where(MedicineCatalog.clinical_area == clinical_area)

        total = (await self._db.execute(count_stmt)).scalar_one()
        items = (
            await self._db.execute(
                stmt.order_by(MedicineCatalog.generic_name).limit(limit).offset(offset)
            )
        ).scalars().all()
        return items, total


class AdherenceReportService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def build_report(
        self,
        patient_id: uuid.UUID,
        start_date: date,
        end_date: date,
    ) -> AdherenceReportResponse:
        med_svc = MedicationService(self._db)
        meds = await med_svc.list_active(patient_id)
        med_ids = [m.id for m in meds]

        logs_by_med: dict[uuid.UUID, list[MedicationAdherenceLog]] = {m.id: [] for m in meds}
        if med_ids:
            res = await self._db.execute(
                select(MedicationAdherenceLog).where(
                    MedicationAdherenceLog.medication_id.in_(med_ids),
                    MedicationAdherenceLog.log_date >= start_date,
                    MedicationAdherenceLog.log_date <= end_date,
                )
            )
            for log in res.scalars().all():
                logs_by_med.setdefault(log.medication_id, []).append(log)

        total_scheduled = 0
        total_taken = 0
        total_missed = 0
        total_skipped = 0
        total_snoozed = 0
        delays_minutes: list[float] = []
        breakdowns: list[MedicationAdherenceBreakdown] = []

        num_days = max(1, (end_date - start_date).days + 1)
        missed_dose_patterns: list[str] = []
        for m in meds:
            if m.is_prn:
                continue  # PRN medicines are not counted in scheduled denominator
            scheds = [s for s in (m.schedules or []) if s.is_active]
            med_scheduled = 0
            for offset in range(num_days):
                d = start_date + timedelta(days=offset)
                if m.start_date and m.start_date > d:
                    continue
                if m.end_date and m.end_date < d:
                    continue
                if scheds:
                    dow_bit = 1 << d.weekday()
                    med_scheduled += sum(1 for s in scheds if s.days_of_week & dow_bit)
                else:
                    med_scheduled += 1

            logs = logs_by_med.get(m.id, [])
            taken = sum(1 for l in logs if l.event_type == DoseEventType.TAKEN)
            missed = sum(1 for l in logs if l.event_type == DoseEventType.MISSED)
            skipped = sum(1 for l in logs if l.event_type == DoseEventType.SKIPPED)
            snoozed = sum(1 for l in logs if l.event_type == DoseEventType.SNOOZED)

            for l in logs:
                if l.event_type == DoseEventType.TAKEN and l.scheduled_timestamp and l.taken_at:
                    diff_min = (l.taken_at - l.scheduled_timestamp).total_seconds() / 60.0
                    if diff_min >= 0:
                        delays_minutes.append(diff_min)

            # Denominator excludes clinician-instructed skipped doses if any, or uses scheduled
            effective_denom = max(0, med_scheduled - skipped)
            rate = round((taken / effective_denom) * 100.0, 1) if effective_denom > 0 else None

            total_scheduled += med_scheduled
            total_taken += taken
            total_missed += missed
            total_skipped += skipped
            total_snoozed += snoozed

            if missed >= 2:
                missed_dose_patterns.append(
                    f"{m.name}: {missed} missed dose(s) recorded between {start_date} and {end_date}."
                )

            breakdowns.append(
                MedicationAdherenceBreakdown(
                    medication_id=m.id,
                    medication_name=m.name,
                    scheduled_doses=med_scheduled,
                    taken_doses=taken,
                    missed_doses=missed,
                    skipped_doses=skipped,
                    snoozed_doses=snoozed,
                    adherence_rate_percent=rate,
                )
            )

        overall_denom = max(0, total_scheduled - total_skipped)
        overall_rate = (
            round((total_taken / overall_denom) * 100.0, 1) if overall_denom > 0 else None
        )
        avg_delay = (
            round(sum(delays_minutes) / len(delays_minutes), 1) if delays_minutes else None
        )

        return AdherenceReportResponse(
            patient_id=patient_id,
            start_date=start_date,
            end_date=end_date,
            scheduled_doses=total_scheduled,
            confirmed_taken_doses=total_taken,
            missed_doses=total_missed,
            skipped_doses=total_skipped,
            snoozed_doses=total_snoozed,
            on_time_adherence_percent=overall_rate,
            average_confirmation_delay_minutes=avg_delay,
            medications=breakdowns,
            missed_dose_patterns=missed_dose_patterns,
        )


class AdverseEventService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def create(
        self,
        patient_id: uuid.UUID,
        data: AdverseEventCreateRequest,
        reporter: User,
    ) -> AdverseEventReport:
        report = AdverseEventReport(
            patient_id=patient_id,
            medication_ids=[str(mid) for mid in data.medication_ids],
            symptoms=data.symptoms,
            onset_at=data.onset_at,
            severity=data.severity,
            recent_med_change=data.recent_med_change,
            context_note=data.context_note,
            reporter_id=reporter.id,
            reporter_role=reporter.role.value,
        )
        self._db.add(report)
        await self._db.flush()
        return report

    async def list_for_patient(self, patient_id: uuid.UUID) -> Sequence[AdverseEventReport]:
        res = await self._db.execute(
            select(AdverseEventReport)
            .where(AdverseEventReport.patient_id == patient_id)
            .order_by(AdverseEventReport.reported_at.desc())
        )
        return res.scalars().all()


class ReconciliationService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_changes(self, patient_id: uuid.UUID) -> MedicationReconciliationResponse:
        meds = await MedicationService(self._db).list_active(patient_id)
        audit_res = await self._db.execute(
            select(MedicationAuditLog)
            .where(MedicationAuditLog.patient_id == patient_id)
            .order_by(MedicationAuditLog.created_at.desc())
            .limit(100)
        )
        logs = audit_res.scalars().all()
        return MedicationReconciliationResponse(
            patient_id=patient_id,
            total_active_medications=len(meds),
            prescribed_count=sum(1 for m in meds if m.medication_type == "prescribed"),
            otc_count=sum(1 for m in meds if m.medication_type == "otc"),
            supplement_count=sum(1 for m in meds if m.medication_type == "supplement"),
            prn_count=sum(1 for m in meds if m.is_prn),
            changes=[MedicationAuditItemResponse.model_validate(l) for l in logs],
        )
