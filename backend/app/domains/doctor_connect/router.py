"""
CogniCompanion — Doctor Connect, Consent, Appointments & WhatsApp Router
=========================================================================
Unified endpoints for:
  - Doctor profiles, admin verification & verified doctor discovery
  - Patient-owned doctor connections & unregistered family-doctor invitations
  - Granular, revocable patient consent & server-side enforcement
  - Role-specific Doctor Portal workspace (connected patients, consented summary, consultation notes)
  - Appointments & WhatsApp Cloud API notifications/webhook
"""

from datetime import date, datetime, timedelta, timezone
from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.domains.auth.dependencies import (
    get_current_user,
    require_role,
    verify_patient_self_or_caregiver_access,
)
from app.domains.doctor_connect.models import (
    Appointment,
    ConsentRecord,
    ConsentScope,
    ConnectionStatus,
    ConsultationRecord,
    DoctorPatientConnection,
    DoctorProfile,
    DoctorVerificationStatus,
    WhatsAppNotificationLog,
)
from app.domains.doctor_connect.schemas import (
    AppointmentResponse,
    ConnectionRespondRequest,
    ConsentRecordResponse,
    ConsultationRecordResponse,
    CreateAppointmentRequest,
    CreateConnectionRequest,
    CreateConsultationNoteRequest,
    DoctorConnectionResponse,
    DoctorPatientListItem,
    DoctorPatientSummaryResponse,
    DoctorProfileResponse,
    DoctorProfileUpsertRequest,
    DoctorVerificationUpdateRequest,
    GrantConsentRequest,
    InviteDoctorRequest,
    N8nDeliveryCallbackRequest,
    N8nInboundWebhookRequest,
    N8nInboundWebhookResponse,
    UpdateAppointmentRequest,
    WhatsAppLogResponse,
    WhatsAppNotifyRequest,
    WhatsAppOptInRequest,
)
from app.domains.doctor_connect.whatsapp_service import (
    WhatsAppService,
    normalize_phone,
    verify_meta_signature,
    verify_n8n_signature,
)
from app.domains.patients.models import Patient, User, UserRole
from app.domains.timeline.service import (
    AdherenceReportService,
    AdverseEventService,
    MedicationService,
)

router = APIRouter(tags=["Doctor Connect"])


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _get_active_doctor_profile(user: User, db: AsyncSession) -> DoctorProfile:
    res = await db.execute(select(DoctorProfile).where(DoctorProfile.user_id == user.id))
    profile = res.scalar_one_or_none()
    if not profile:
        raise NotFoundError("DoctorProfile")
    return profile


async def _get_granted_scopes(
    db: AsyncSession, patient_id: uuid.UUID, recipient_user_id: uuid.UUID
) -> set[ConsentScope]:
    now = datetime.now(timezone.utc)
    res = await db.execute(
        select(ConsentRecord).where(
            ConsentRecord.patient_id == patient_id,
            ConsentRecord.recipient_user_id == recipient_user_id,
            ConsentRecord.revoked_at.is_(None),
        )
    )
    scopes: set[ConsentScope] = set()
    for rec in res.scalars().all():
        if rec.expires_at is None or rec.expires_at > now:
            scopes.add(rec.scope)
    return scopes


async def _require_doctor_patient_access(
    db: AsyncSession, doctor_user: User, patient_id: uuid.UUID
) -> tuple[DoctorProfile, set[ConsentScope]]:
    profile = await _get_active_doctor_profile(doctor_user, db)
    conn_res = await db.execute(
        select(DoctorPatientConnection).where(
            DoctorPatientConnection.patient_id == patient_id,
            DoctorPatientConnection.doctor_profile_id == profile.id,
            DoctorPatientConnection.status == ConnectionStatus.ACTIVE,
        )
    )
    if not conn_res.scalar_one_or_none():
        raise ForbiddenError("No active patient-doctor connection exists.")
    scopes = await _get_granted_scopes(db, patient_id, doctor_user.id)
    return profile, scopes


# ── Doctor Profiles & Discovery ───────────────────────────────────────────────

@router.post(
    "/doctors/profile",
    response_model=DoctorProfileResponse,
    summary="Create or update the authenticated doctor's profile",
)
async def upsert_doctor_profile(
    body: DoctorProfileUpsertRequest,
    doctor_user: Annotated[User, Depends(require_role(UserRole.DOCTOR, UserRole.ADMIN))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DoctorProfileResponse:
    res = await db.execute(select(DoctorProfile).where(DoctorProfile.user_id == doctor_user.id))
    profile = res.scalar_one_or_none()
    if profile is None:
        profile = DoctorProfile(user_id=doctor_user.id, **body.model_dump())
        db.add(profile)
    else:
        for k, v in body.model_dump().items():
            setattr(profile, k, v)
    await db.flush()
    return DoctorProfileResponse.model_validate(profile)


@router.patch(
    "/doctors/{doctor_profile_id}/verify",
    response_model=DoctorProfileResponse,
    summary="Update doctor verification status (Admin only)",
)
async def verify_doctor_profile(
    doctor_profile_id: uuid.UUID,
    body: DoctorVerificationUpdateRequest,
    _: Annotated[User, Depends(require_role(UserRole.ADMIN))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DoctorProfileResponse:
    res = await db.execute(select(DoctorProfile).where(DoctorProfile.id == doctor_profile_id))
    profile = res.scalar_one_or_none()
    if not profile:
        raise NotFoundError("DoctorProfile")
    profile.verification_status = body.verification_status
    await db.flush()
    return DoctorProfileResponse.model_validate(profile)


@router.get(
    "/doctors",
    response_model=list[DoctorProfileResponse],
    summary="Discover verified doctors",
)
async def discover_doctors(
    db: Annotated[AsyncSession, Depends(get_db)],
    _: Annotated[User, Depends(get_current_user)],
    q: str | None = Query(default=None),
    speciality: str | None = Query(default=None),
    city: str | None = Query(default=None),
) -> list[DoctorProfileResponse]:
    stmt = select(DoctorProfile).where(
        DoctorProfile.verification_status == DoctorVerificationStatus.VERIFIED
    )
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(DoctorProfile.full_name.ilike(like))
    if speciality:
        stmt = stmt.where(DoctorProfile.speciality.ilike(f"%{speciality.strip()}%"))
    if city:
        stmt = stmt.where(DoctorProfile.city.ilike(f"%{city.strip()}%"))
    res = await db.execute(stmt.order_by(DoctorProfile.full_name))
    return [DoctorProfileResponse.model_validate(p) for p in res.scalars().all()]


# ── Patient-Owned Connections & Invitations ───────────────────────────────────

@router.post(
    "/patients/{patient_id}/doctor-connections",
    response_model=DoctorConnectionResponse,
    status_code=201,
    summary="Request a connection with a verified doctor",
)
async def request_doctor_connection(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    body: CreateConnectionRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DoctorConnectionResponse:
    doc_res = await db.execute(
        select(DoctorProfile).where(
            DoctorProfile.id == body.doctor_profile_id,
            DoctorProfile.verification_status == DoctorVerificationStatus.VERIFIED,
        )
    )
    doc = doc_res.scalar_one_or_none()
    if not doc:
        raise NotFoundError("Verified DoctorProfile")

    dup = await db.execute(
        select(DoctorPatientConnection).where(
            DoctorPatientConnection.patient_id == patient_id,
            DoctorPatientConnection.doctor_profile_id == doc.id,
            DoctorPatientConnection.status.in_([ConnectionStatus.PENDING, ConnectionStatus.ACTIVE]),
        )
    )
    if dup.scalar_one_or_none():
        raise ConflictError("Connection already exists or is pending.")

    conn = DoctorPatientConnection(
        patient_id=patient_id,
        doctor_profile_id=doc.id,
        status=ConnectionStatus.PENDING,
        initiated_by=current_user.id,
    )
    db.add(conn)
    await db.flush()
    res = await db.execute(
        select(DoctorPatientConnection)
        .options(selectinload(DoctorPatientConnection.doctor_profile))
        .where(DoctorPatientConnection.id == conn.id)
    )
    return DoctorConnectionResponse.model_validate(res.scalar_one())


@router.post(
    "/patients/{patient_id}/doctor-connections/invite",
    response_model=DoctorConnectionResponse,
    status_code=201,
    summary="Invite an existing unregistered family doctor",
)
async def invite_family_doctor(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    body: InviteDoctorRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DoctorConnectionResponse:
    conn = DoctorPatientConnection(
        patient_id=patient_id,
        doctor_profile_id=None,
        invited_doctor_name=body.doctor_name,
        invited_doctor_phone=body.doctor_phone,
        invited_doctor_email=body.doctor_email,
        status=ConnectionStatus.INVITED,
        initiated_by=current_user.id,
    )
    db.add(conn)
    await db.flush()
    if body.doctor_phone:
        await WhatsAppService(db).send_message(
            patient_id=patient_id,
            recipient_phone=body.doctor_phone,
            recipient_role="doctor",
            event_type="doctor_invitation",
            message_body=(
                f"CogniCompanion Care: You have been invited by a patient to connect as their doctor. "
                f"Please register on the CogniCompanion portal to review the request."
            ),
        )
    return DoctorConnectionResponse.model_validate(conn)


@router.get(
    "/patients/{patient_id}/doctor-connections",
    response_model=list[DoctorConnectionResponse],
    summary="List patient's doctor connections",
)
async def list_patient_connections(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[DoctorConnectionResponse]:
    res = await db.execute(
        select(DoctorPatientConnection)
        .options(selectinload(DoctorPatientConnection.doctor_profile))
        .where(DoctorPatientConnection.patient_id == patient_id)
        .order_by(DoctorPatientConnection.created_at.desc())
    )
    return [DoctorConnectionResponse.model_validate(c) for c in res.scalars().all()]


@router.post(
    "/patients/{patient_id}/doctor-connections/{connection_id}/revoke",
    response_model=DoctorConnectionResponse,
    summary="Revoke a doctor connection",
)
async def revoke_doctor_connection(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    connection_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DoctorConnectionResponse:
    res = await db.execute(
        select(DoctorPatientConnection)
        .options(selectinload(DoctorPatientConnection.doctor_profile))
        .where(
            DoctorPatientConnection.id == connection_id,
            DoctorPatientConnection.patient_id == patient_id,
        )
    )
    conn = res.scalar_one_or_none()
    if not conn:
        raise NotFoundError("DoctorPatientConnection")
    conn.status = ConnectionStatus.REVOKED
    await db.flush()
    return DoctorConnectionResponse.model_validate(conn)


# ── Patient Consent & Permissions ─────────────────────────────────────────────

@router.post(
    "/patients/{patient_id}/consents",
    response_model=list[ConsentRecordResponse],
    status_code=201,
    summary="Grant granular data-sharing consent scopes",
)
async def grant_consents(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    body: GrantConsentRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ConsentRecordResponse]:
    created: list[ConsentRecord] = []
    for scope in body.scopes:
        existing_res = await db.execute(
            select(ConsentRecord).where(
                ConsentRecord.patient_id == patient_id,
                ConsentRecord.recipient_user_id == body.recipient_user_id,
                ConsentRecord.scope == scope,
                ConsentRecord.revoked_at.is_(None),
            )
        )
        existing = existing_res.scalar_one_or_none()
        if existing:
            created.append(existing)
            continue
        rec = ConsentRecord(
            patient_id=patient_id,
            recipient_user_id=body.recipient_user_id,
            recipient_type=body.recipient_type,
            scope=scope,
            purpose=body.purpose,
            consent_method=body.consent_method,
        )
        db.add(rec)
        await db.flush()
        created.append(rec)
    return [ConsentRecordResponse.model_validate(c) for c in created]


@router.get(
    "/patients/{patient_id}/consents",
    response_model=list[ConsentRecordResponse],
    summary="List consent records for a patient",
)
async def list_consents(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ConsentRecordResponse]:
    res = await db.execute(
        select(ConsentRecord)
        .where(ConsentRecord.patient_id == patient_id)
        .order_by(ConsentRecord.granted_at.desc())
    )
    return [ConsentRecordResponse.model_validate(c) for c in res.scalars().all()]


@router.post(
    "/patients/{patient_id}/consents/{consent_id}/revoke",
    response_model=ConsentRecordResponse,
    summary="Revoke a granted consent record",
)
async def revoke_consent(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    consent_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConsentRecordResponse:
    res = await db.execute(
        select(ConsentRecord).where(
            ConsentRecord.id == consent_id,
            ConsentRecord.patient_id == patient_id,
        )
    )
    rec = res.scalar_one_or_none()
    if not rec:
        raise NotFoundError("ConsentRecord")
    rec.revoked_at = datetime.now(timezone.utc)
    await db.flush()
    return ConsentRecordResponse.model_validate(rec)


# ── Doctor Portal Endpoints (Role-gated + Consent-enforced) ───────────────────

@router.get(
    "/doctor/patients",
    response_model=list[DoctorPatientListItem],
    summary="List connected and pending patients for the authenticated doctor",
)
async def list_doctor_patients(
    doctor_user: Annotated[User, Depends(require_role(UserRole.DOCTOR, UserRole.ADMIN))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[DoctorPatientListItem]:
    profile = await _get_active_doctor_profile(doctor_user, db)
    res = await db.execute(
        select(DoctorPatientConnection, Patient, User)
        .join(Patient, DoctorPatientConnection.patient_id == Patient.id)
        .join(User, Patient.user_id == User.id)
        .where(
            DoctorPatientConnection.doctor_profile_id == profile.id,
            DoctorPatientConnection.status.in_([ConnectionStatus.PENDING, ConnectionStatus.ACTIVE]),
        )
        .order_by(DoctorPatientConnection.created_at.desc())
    )
    items: list[DoctorPatientListItem] = []
    for conn, pat, pat_user in res.all():
        scopes = (
            await _get_granted_scopes(db, pat.id, doctor_user.id)
            if conn.status == ConnectionStatus.ACTIVE
            else set()
        )
        items.append(
            DoctorPatientListItem(
                connection_id=conn.id,
                patient_id=pat.id,
                patient_name=pat_user.full_name,
                connection_status=conn.status,
                granted_scopes=sorted(s.value for s in scopes),
            )
        )
    return items


@router.post(
    "/doctor/connections/{connection_id}/respond",
    response_model=DoctorConnectionResponse,
    summary="Doctor accepts or rejects a connection request",
)
async def respond_doctor_connection(
    connection_id: uuid.UUID,
    body: ConnectionRespondRequest,
    doctor_user: Annotated[User, Depends(require_role(UserRole.DOCTOR, UserRole.ADMIN))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DoctorConnectionResponse:
    profile = await _get_active_doctor_profile(doctor_user, db)
    res = await db.execute(
        select(DoctorPatientConnection)
        .options(selectinload(DoctorPatientConnection.doctor_profile))
        .where(
            DoctorPatientConnection.id == connection_id,
            DoctorPatientConnection.doctor_profile_id == profile.id,
        )
    )
    conn = res.scalar_one_or_none()
    if not conn:
        raise NotFoundError("DoctorPatientConnection")
    conn.status = ConnectionStatus.ACTIVE if body.accept else ConnectionStatus.REJECTED
    await db.flush()
    return DoctorConnectionResponse.model_validate(conn)


@router.get(
    "/doctor/patients/{patient_id}/summary",
    response_model=DoctorPatientSummaryResponse,
    summary="Get consent-filtered clinical summary for a connected patient",
)
async def get_doctor_patient_summary(
    patient_id: uuid.UUID,
    doctor_user: Annotated[User, Depends(require_role(UserRole.DOCTOR, UserRole.ADMIN))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DoctorPatientSummaryResponse:
    profile, scopes = await _require_doctor_patient_access(db, doctor_user, patient_id)

    if not scopes:
        raise ForbiddenError("Patient has not granted any data-sharing consent scopes.")

    pat_res = await db.execute(
        select(Patient, User)
        .join(User, Patient.user_id == User.id)
        .where(Patient.id == patient_id)
    )
    row = pat_res.first()
    if not row:
        raise NotFoundError("Patient")
    _, pat_user = row

    meds_out = None
    if ConsentScope.MEDICATIONS in scopes:
        meds = await MedicationService(db).list_active(patient_id)
        meds_out = [
            {
                "id": str(m.id),
                "name": m.name,
                "dosage": m.dosage,
                "medication_type": m.medication_type,
                "is_prn": m.is_prn,
                "instructions": m.instructions,
                "entry_provenance": m.entry_provenance,
            }
            for m in meds
        ]

    adherence_out = None
    if ConsentScope.ADHERENCE in scopes:
        end = date.today()
        start = end - timedelta(days=6)
        rep = await AdherenceReportService(db).build_report(patient_id, start, end)
        adherence_out = rep.model_dump(mode="json")

    adverse_out = None
    if ConsentScope.ADVERSE_EVENTS in scopes:
        aes = await AdverseEventService(db).list_for_patient(patient_id)
        adverse_out = [
            {
                "id": str(a.id),
                "symptoms": a.symptoms,
                "severity": a.severity.value if hasattr(a.severity, "value") else str(a.severity),
                "recent_med_change": a.recent_med_change,
                "reported_at": a.reported_at.isoformat(),
            }
            for a in aes
        ]

    appts_out = None
    if ConsentScope.APPOINTMENTS in scopes:
        appt_res = await db.execute(
            select(Appointment)
            .options(selectinload(Appointment.doctor_profile))
            .where(
                Appointment.patient_id == patient_id,
                Appointment.doctor_profile_id == profile.id,
            )
            .order_by(Appointment.requested_datetime.desc())
        )
        appts_out = [AppointmentResponse.model_validate(a) for a in appt_res.scalars().all()]

    notes_res = await db.execute(
        select(ConsultationRecord)
        .where(
            ConsultationRecord.patient_id == patient_id,
            ConsultationRecord.doctor_profile_id == profile.id,
        )
        .order_by(ConsultationRecord.created_at.desc())
    )
    notes_out = [ConsultationRecordResponse.model_validate(n) for n in notes_res.scalars().all()]

    return DoctorPatientSummaryResponse(
        patient_id=patient_id,
        patient_name=pat_user.full_name,
        granted_scopes=sorted(s.value for s in scopes),
        medications=meds_out,
        adherence_report=adherence_out,
        adverse_events=adverse_out,
        appointments=appts_out,
        consultation_notes=notes_out,
    )


@router.post(
    "/doctor/patients/{patient_id}/consultations",
    response_model=ConsultationRecordResponse,
    status_code=201,
    summary="Record consultation & follow-up notes for a connected patient",
)
async def create_consultation_note(
    patient_id: uuid.UUID,
    body: CreateConsultationNoteRequest,
    doctor_user: Annotated[User, Depends(require_role(UserRole.DOCTOR, UserRole.ADMIN))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConsultationRecordResponse:
    profile, _ = await _require_doctor_patient_access(db, doctor_user, patient_id)
    rec = ConsultationRecord(
        appointment_id=body.appointment_id,
        patient_id=patient_id,
        doctor_profile_id=profile.id,
        notes=body.notes,
        follow_up_instructions=body.follow_up_instructions,
        follow_up_date=body.follow_up_date,
    )
    db.add(rec)
    await db.flush()
    return ConsultationRecordResponse.model_validate(rec)


# ── Appointments ──────────────────────────────────────────────────────────────

@router.post(
    "/patients/{patient_id}/appointments",
    response_model=AppointmentResponse,
    status_code=201,
    summary="Request an appointment with a connected doctor",
)
async def request_appointment(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    body: CreateAppointmentRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AppointmentResponse:
    doc_res = await db.execute(
        select(DoctorProfile).where(DoctorProfile.id == body.doctor_profile_id)
    )
    if not doc_res.scalar_one_or_none():
        raise NotFoundError("DoctorProfile")
    appt = Appointment(
        patient_id=patient_id,
        doctor_profile_id=body.doctor_profile_id,
        requested_by=current_user.id,
        requested_datetime=body.requested_datetime,
        consultation_mode=body.consultation_mode,
        reason=body.reason,
    )
    db.add(appt)
    await db.flush()
    res = await db.execute(
        select(Appointment)
        .options(selectinload(Appointment.doctor_profile))
        .where(Appointment.id == appt.id)
    )
    return AppointmentResponse.model_validate(res.scalar_one())


@router.get(
    "/patients/{patient_id}/appointments",
    response_model=list[AppointmentResponse],
    summary="List appointments for a patient",
)
async def list_patient_appointments(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[AppointmentResponse]:
    res = await db.execute(
        select(Appointment)
        .options(selectinload(Appointment.doctor_profile))
        .where(Appointment.patient_id == patient_id)
        .order_by(Appointment.requested_datetime.desc())
    )
    return [AppointmentResponse.model_validate(a) for a in res.scalars().all()]


@router.get(
    "/doctor/appointments",
    response_model=list[AppointmentResponse],
    summary="List appointments for the authenticated doctor",
)
async def list_doctor_appointments(
    doctor_user: Annotated[User, Depends(require_role(UserRole.DOCTOR, UserRole.ADMIN))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[AppointmentResponse]:
    profile = await _get_active_doctor_profile(doctor_user, db)
    res = await db.execute(
        select(Appointment)
        .options(selectinload(Appointment.doctor_profile))
        .where(Appointment.doctor_profile_id == profile.id)
        .order_by(Appointment.requested_datetime.desc())
    )
    return [AppointmentResponse.model_validate(a) for a in res.scalars().all()]


@router.patch(
    "/doctor/appointments/{appointment_id}",
    response_model=AppointmentResponse,
    summary="Doctor confirms, reschedules, completes, or cancels an appointment",
)
async def update_doctor_appointment(
    appointment_id: uuid.UUID,
    body: UpdateAppointmentRequest,
    doctor_user: Annotated[User, Depends(require_role(UserRole.DOCTOR, UserRole.ADMIN))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AppointmentResponse:
    profile = await _get_active_doctor_profile(doctor_user, db)
    res = await db.execute(
        select(Appointment)
        .options(selectinload(Appointment.doctor_profile))
        .where(
            Appointment.id == appointment_id,
            Appointment.doctor_profile_id == profile.id,
        )
    )
    appt = res.scalar_one_or_none()
    if not appt:
        raise NotFoundError("Appointment")
    appt.status = body.status
    if body.confirmed_datetime is not None:
        appt.confirmed_datetime = body.confirmed_datetime
    await db.flush()
    return AppointmentResponse.model_validate(appt)


# ── WhatsApp Notifications & Webhook ──────────────────────────────────────────

@router.post(
    "/patients/{patient_id}/whatsapp/notify",
    response_model=WhatsAppLogResponse,
    status_code=201,
    summary="Send an authorised WhatsApp notification (or dry-run log)",
)
async def send_whatsapp_notification(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    body: WhatsAppNotifyRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> WhatsAppLogResponse:
    try:
        log = await WhatsAppService(db).send_message(
            patient_id=patient_id,
            recipient_phone=body.recipient_phone,
            recipient_role=body.recipient_role,
            event_type=body.event_type,
            message_body=body.message_body,
            template_name=body.template_name,
            template_params=body.template_params,
            language=body.language,
            idempotency_key=body.idempotency_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return WhatsAppLogResponse.model_validate(log)


@router.post(
    "/patients/{patient_id}/whatsapp/opt-in",
    summary="Re-enable WhatsApp alerts for a previously opted-out phone number",
)
async def opt_in_whatsapp_alerts(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    body: WhatsAppOptInRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    try:
        norm = normalize_phone(body.phone_number)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    await WhatsAppService(db).record_opt_in(norm)
    return {"status": "opted_in", "phone_number": norm}


@router.get(
    "/patients/{patient_id}/whatsapp/logs",
    response_model=list[WhatsAppLogResponse],
    summary="List WhatsApp notification audit logs for a patient",
)
async def list_whatsapp_logs(
    patient_id: Annotated[uuid.UUID, Depends(verify_patient_self_or_caregiver_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[WhatsAppLogResponse]:
    res = await db.execute(
        select(WhatsAppNotificationLog)
        .where(WhatsAppNotificationLog.patient_id == patient_id)
        .order_by(WhatsAppNotificationLog.created_at.desc())
        .limit(50)
    )
    return [WhatsAppLogResponse.model_validate(l) for l in res.scalars().all()]


@router.get("/whatsapp/webhook", summary="Meta WhatsApp webhook verification")
async def verify_whatsapp_webhook(
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
) -> Response:
    settings = get_settings()
    if hub_mode == "subscribe" and hub_verify_token == settings.WHATSAPP_VERIFY_TOKEN:
        return Response(content=hub_challenge or "", media_type="text/plain")
    return Response(status_code=403, content="Verification failed")


@router.post("/whatsapp/webhook", summary="Handle inbound Meta WhatsApp interactive commands")
async def handle_whatsapp_webhook(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    x_hub_signature_256: Annotated[str | None, Header(alias="X-Hub-Signature-256")] = None,
) -> dict:
    raw_body = await request.body()
    settings = get_settings()
    if not verify_meta_signature(
        app_secret=settings.WHATSAPP_APP_SECRET,
        signature_header=x_hub_signature_256,
        raw_body=raw_body,
    ):
        raise HTTPException(status_code=401, detail="Invalid or unconfigured Meta webhook signature")

    import json as _json
    payload = _json.loads(raw_body.decode("utf-8")) if raw_body else {}
    svc = WhatsAppService(db)
    processed = 0

    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for msg in value.get("messages", []):
                raw_phone = msg.get("from", "")
                msg_id = msg.get("id")
                try:
                    norm_phone = normalize_phone(raw_phone)
                except ValueError:
                    continue
                if await svc.is_duplicate_inbound_message(msg_id):
                    continue

                text_body = (msg.get("text") or {}).get("body", "")
                identity = await svc.resolve_phone_identity(norm_phone)
                cmd, reply = svc.build_command_reply(text_body, identity=identity)
                if cmd == "STOP":
                    await svc.record_opt_out(norm_phone)

                pids = identity.get("patient_ids") or []
                single_pid = pids[0] if len(pids) == 1 else None
                await svc.send_message(
                    patient_id=single_pid,
                    recipient_phone=norm_phone,
                    recipient_role=identity.get("role") or "caregiver",
                    event_type="inbound_command_reply",
                    command_or_template=cmd,
                    message_body=reply,
                    inbound_message_id=msg_id,
                    skip_outbound_dispatch=True,
                )
                processed += 1

    return {"status": "ok", "processed": processed}


@router.post(
    "/whatsapp/n8n/inbound",
    response_model=N8nInboundWebhookResponse,
    summary="Handle inbound WhatsApp interactive commands forwarded from n8n",
)
async def handle_n8n_inbound_webhook(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    x_n8n_timestamp: Annotated[str | None, Header(alias="X-N8N-Timestamp")] = None,
    x_n8n_signature: Annotated[str | None, Header(alias="X-N8N-Signature")] = None,
) -> N8nInboundWebhookResponse:
    raw_body = await request.body()
    settings = get_settings()
    if not verify_n8n_signature(
        secret=settings.N8N_INBOUND_HMAC_SECRET,
        timestamp_header=x_n8n_timestamp,
        signature_header=x_n8n_signature,
        raw_body=raw_body,
        tolerance_seconds=settings.N8N_SIGNATURE_TOLERANCE_SECONDS,
    ):
        raise HTTPException(status_code=401, detail="Invalid or expired n8n inbound signature")

    body = N8nInboundWebhookRequest.model_validate_json(raw_body)
    if body.raw_meta_body is not None:
        if not verify_meta_signature(
            app_secret=settings.WHATSAPP_APP_SECRET,
            signature_header=body.meta_signature,
            raw_body=body.raw_meta_body.encode("utf-8"),
        ):
            raise HTTPException(status_code=401, detail="Invalid forwarded Meta signature")

    try:
        norm_phone = normalize_phone(body.sender_phone)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    svc = WhatsAppService(db)
    if await svc.is_duplicate_inbound_message(body.message_id):
        return N8nInboundWebhookResponse(
            command="DUPLICATE",
            reply_text="",
            recipient_phone=norm_phone,
            bound_to_user=False,
            deduplicated=True,
        )

    identity = await svc.resolve_phone_identity(norm_phone)
    cmd, reply = svc.build_command_reply(body.message_text, identity=identity)
    if cmd == "STOP":
        await svc.record_opt_out(norm_phone)

    pids = identity.get("patient_ids") or []
    single_pid = pids[0] if len(pids) == 1 else None
    await svc.send_message(
        patient_id=single_pid,
        recipient_phone=norm_phone,
        recipient_role=identity.get("role") or body.recipient_role,
        event_type="inbound_command_reply",
        command_or_template=cmd,
        message_body=reply,
        inbound_message_id=body.message_id,
        skip_outbound_dispatch=True,
    )
    return N8nInboundWebhookResponse(
        command=cmd,
        reply_text=reply,
        recipient_phone=norm_phone,
        bound_to_user=bool(identity.get("bound")),
    )


@router.post(
    "/whatsapp/n8n/callback",
    response_model=WhatsAppLogResponse,
    summary="Receive async WhatsApp delivery status callbacks from n8n",
)
async def handle_n8n_delivery_callback(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    x_n8n_timestamp: Annotated[str | None, Header(alias="X-N8N-Timestamp")] = None,
    x_n8n_signature: Annotated[str | None, Header(alias="X-N8N-Signature")] = None,
) -> WhatsAppLogResponse:
    raw_body = await request.body()
    settings = get_settings()
    if not verify_n8n_signature(
        secret=settings.N8N_INBOUND_HMAC_SECRET,
        timestamp_header=x_n8n_timestamp,
        signature_header=x_n8n_signature,
        raw_body=raw_body,
        tolerance_seconds=settings.N8N_SIGNATURE_TOLERANCE_SECONDS,
    ):
        raise HTTPException(status_code=401, detail="Invalid or expired n8n callback signature")

    body = N8nDeliveryCallbackRequest.model_validate_json(raw_body)
    try:
        log = await WhatsAppService(db).apply_delivery_callback(
            log_id=body.log_id,
            status=body.status,
            provider_message_id=body.provider_message_id,
            error_code=body.error_code,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not log:
        raise NotFoundError("WhatsAppNotificationLog")
    return WhatsAppLogResponse.model_validate(log)
