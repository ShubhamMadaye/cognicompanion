"""Pydantic v2 schemas for Doctor Connect, Consent, Appointments & WhatsApp."""

from datetime import date, datetime
import uuid
from pydantic import BaseModel, Field

from app.domains.doctor_connect.models import (
    AppointmentStatus,
    ConnectionStatus,
    ConsentScope,
    DoctorVerificationStatus,
)


class DoctorProfileUpsertRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    qualifications: str | None = Field(default=None, max_length=200)
    speciality: str = Field(min_length=2, max_length=120)
    registration_number: str | None = Field(default=None, max_length=100)
    clinic_name: str | None = Field(default=None, max_length=200)
    city: str | None = Field(default=None, max_length=120)
    locality: str | None = Field(default=None, max_length=120)
    languages: list[str] = Field(default_factory=list)
    consultation_modes: list[str] = Field(default_factory=lambda: ["in_person"])
    availability_note: str | None = Field(default=None, max_length=300)


class DoctorProfileResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    qualifications: str | None
    speciality: str
    registration_number: str | None
    clinic_name: str | None
    city: str | None
    locality: str | None
    languages: list[str]
    consultation_modes: list[str]
    availability_note: str | None
    verification_status: DoctorVerificationStatus
    created_at: datetime


class DoctorVerificationUpdateRequest(BaseModel):
    verification_status: DoctorVerificationStatus


class CreateConnectionRequest(BaseModel):
    doctor_profile_id: uuid.UUID


class InviteDoctorRequest(BaseModel):
    doctor_name: str = Field(min_length=2, max_length=200)
    doctor_phone: str | None = Field(default=None, max_length=30)
    doctor_email: str | None = Field(default=None, max_length=255)


class DoctorConnectionResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    patient_id: uuid.UUID
    doctor_profile_id: uuid.UUID | None
    invited_doctor_name: str | None
    invited_doctor_phone: str | None
    invited_doctor_email: str | None
    status: ConnectionStatus
    created_at: datetime
    doctor_profile: DoctorProfileResponse | None = None


class ConnectionRespondRequest(BaseModel):
    accept: bool


class GrantConsentRequest(BaseModel):
    recipient_user_id: uuid.UUID
    recipient_type: str = Field(pattern="^(doctor|caregiver)$")
    scopes: list[ConsentScope] = Field(min_length=1)
    purpose: str = Field(default="Care coordination", max_length=250)
    consent_method: str = Field(default="in_app", max_length=40)


class ConsentRecordResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    patient_id: uuid.UUID
    recipient_user_id: uuid.UUID
    recipient_type: str
    scope: ConsentScope
    purpose: str
    granted_at: datetime
    expires_at: datetime | None
    revoked_at: datetime | None
    consent_version: str
    consent_method: str


class CreateAppointmentRequest(BaseModel):
    doctor_profile_id: uuid.UUID
    requested_datetime: datetime
    consultation_mode: str = Field(default="in_person", max_length=40)
    reason: str | None = Field(default=None, max_length=1000)


class UpdateAppointmentRequest(BaseModel):
    status: AppointmentStatus
    confirmed_datetime: datetime | None = None


class AppointmentResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    patient_id: uuid.UUID
    doctor_profile_id: uuid.UUID
    requested_datetime: datetime
    confirmed_datetime: datetime | None
    consultation_mode: str
    reason: str | None
    status: AppointmentStatus
    created_at: datetime
    doctor_profile: DoctorProfileResponse | None = None


class CreateConsultationNoteRequest(BaseModel):
    appointment_id: uuid.UUID | None = None
    notes: str = Field(min_length=2, max_length=4000)
    follow_up_instructions: str | None = Field(default=None, max_length=2000)
    follow_up_date: date | None = None


class ConsultationRecordResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    appointment_id: uuid.UUID | None
    patient_id: uuid.UUID
    doctor_profile_id: uuid.UUID
    notes: str
    follow_up_instructions: str | None
    follow_up_date: date | None
    created_at: datetime


class WhatsAppNotifyRequest(BaseModel):
    recipient_phone: str = Field(min_length=6, max_length=30)
    recipient_role: str = Field(pattern="^(patient|caregiver|doctor)$")
    event_type: str = Field(min_length=2, max_length=60)
    template_name: str | None = Field(default=None, max_length=80)
    template_params: list[str] = Field(default_factory=list, max_length=10)
    language: str = Field(default="en", max_length=16)
    idempotency_key: str | None = Field(default=None, max_length=120)
    message_body: str = Field(default="", max_length=1500)


class WhatsAppLogResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    patient_id: uuid.UUID | None
    idempotency_key: str | None
    recipient_phone: str
    recipient_role: str
    event_type: str
    command_or_template: str | None
    message_body: str
    delivery_status: str
    provider_message_id: str | None
    error_code: str | None
    created_at: datetime


class N8nInboundWebhookRequest(BaseModel):
    sender_phone: str = Field(min_length=3, max_length=32)
    message_text: str = Field(default="", max_length=2000)
    message_id: str | None = Field(default=None, max_length=120)
    recipient_role: str = Field(default="caregiver", max_length=32)
    raw_meta_body: str | None = None
    meta_signature: str | None = None


class N8nInboundWebhookResponse(BaseModel):
    status: str = "ok"
    command: str
    reply_text: str
    recipient_phone: str
    bound_to_user: bool = False
    deduplicated: bool = False


class WhatsAppOptInRequest(BaseModel):
    phone_number: str = Field(min_length=6, max_length=32)


class N8nDeliveryCallbackRequest(BaseModel):
    log_id: uuid.UUID
    status: str = Field(pattern="^(queued|sent|delivered|read|failed)$")
    provider_message_id: str | None = Field(default=None, max_length=120)
    error_code: str | None = Field(default=None, max_length=80)


class DoctorPatientListItem(BaseModel):
    connection_id: uuid.UUID
    patient_id: uuid.UUID
    patient_name: str
    connection_status: ConnectionStatus
    granted_scopes: list[str]


class DoctorPatientSummaryResponse(BaseModel):
    patient_id: uuid.UUID
    patient_name: str
    granted_scopes: list[str]
    medications: list[dict] | None = None
    adherence_report: dict | None = None
    adverse_events: list[dict] | None = None
    appointments: list[AppointmentResponse] | None = None
    consultation_notes: list[ConsultationRecordResponse] = Field(default_factory=list)
