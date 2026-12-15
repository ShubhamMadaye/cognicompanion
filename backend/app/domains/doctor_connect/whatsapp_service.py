"""
CogniCompanion — WhatsApp Business Cloud API & n8n Bridge Service
==================================================================
Handles:
  - Strict E.164 phone normalization (default region IN)
  - Fail-closed directional HMAC-SHA256 + timestamp signing/verification
  - Fail-closed Meta X-Hub-Signature-256 verification
  - Race-safe STOP opt-out persistence, opt-in resume, and pre-send suppression
  - Race-safe idempotency + async queued -> monotonic callback lifecycle
  - Template-only outbound alerts (both n8n and direct Meta Cloud API fallback)
  - Restricted inbound commands (STATUS, REPORT, APPOINTMENT, HELP, STOP) with
    multi-link phone-to-user resolution and inbound message deduplication.
"""

from datetime import datetime, timezone
import enum
import hashlib
import hmac
import json
import logging
import re
import time
from typing import NamedTuple
import uuid

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.domains.doctor_connect.models import (
    ConsentRecord,
    ConsentScope,
    ConnectionStatus,
    DoctorPatientConnection,
    DoctorProfile,
    WhatsAppNotificationLog,
    WhatsAppOptOut,
)
from app.domains.patients.models import CaregiverPatient, Patient, User, UserRole

logger = logging.getLogger(__name__)

SUPPORTED_COMMANDS = {"STATUS", "REPORT", "APPOINTMENT", "HELP", "STOP"}
STOP_KEYWORDS = {"STOP", "UNSUBSCRIBE", "CANCEL", "END", "QUIT"}

_http_client: httpx.AsyncClient | None = None


def _get_http_client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(timeout=8.0)
    return _http_client


class WhatsAppDeliveryStatus(str, enum.Enum):
    QUEUED = "queued"
    SENT = "sent"
    DELIVERED = "delivered"
    READ = "read"
    FAILED = "failed"
    DRY_RUN = "dry_run"
    SKIPPED_OPTED_OUT = "skipped_opted_out"
    REPLY_SENT = "reply_sent"


DELIVERY_STATUS_RANK: dict[str, int] = {
    WhatsAppDeliveryStatus.QUEUED.value: 1,
    WhatsAppDeliveryStatus.SENT.value: 2,
    WhatsAppDeliveryStatus.DELIVERED.value: 3,
    WhatsAppDeliveryStatus.READ.value: 4,
}
CALLBACK_ALLOWED_STATUSES = {"queued", "sent", "delivered", "read", "failed"}


class WhatsAppCommandResult(NamedTuple):
    command: str
    reply_text: str


def normalize_phone(phone: str, default_region: str = "IN") -> str:
    """
    Normalize a phone number to strict E.164 (`+<digits>`).
    Raises ValueError on empty or invalid numbers rather than inventing a fallback.
    """
    raw = (phone or "").strip()
    if not raw:
        raise ValueError("Phone number is required")

    stripped = re.sub(r"[\s\-().]", "", raw)
    if stripped.startswith("+"):
        digits = stripped[1:]
        if not digits.isdigit() or not (7 <= len(digits) <= 15):
            raise ValueError("Invalid E.164 phone number")
        return f"+{digits}"

    if not stripped.isdigit():
        raise ValueError("Invalid phone number characters")

    if default_region == "IN":
        if len(stripped) == 11 and stripped.startswith("0"):
            return f"+91{stripped[1:]}"
        if len(stripped) == 10 and stripped[0] in "6789":
            return f"+91{stripped}"

    if 11 <= len(stripped) <= 15:
        return f"+{stripped}"

    raise ValueError("Invalid phone number length or format")


def sign_n8n_payload(secret: str, timestamp: str, raw_body: bytes) -> str:
    """Compute `sha256=<hex>` HMAC over `<timestamp>.<raw_body>`."""
    signed = f"{timestamp}.".encode("utf-8") + raw_body
    digest = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_n8n_signature(
    *,
    secret: str,
    timestamp_header: str | None,
    signature_header: str | None,
    raw_body: bytes,
    tolerance_seconds: int = 300,
) -> bool:
    """Fail-closed directional HMAC-SHA256 + timestamp freshness verifier."""
    if not secret or not timestamp_header or not signature_header:
        return False
    try:
        ts = int(timestamp_header.strip())
    except ValueError:
        return False
    if abs(int(time.time()) - ts) > tolerance_seconds:
        return False
    expected = sign_n8n_payload(secret, timestamp_header.strip(), raw_body)
    return hmac.compare_digest(expected, signature_header.strip())


def verify_meta_signature(
    *,
    app_secret: str,
    signature_header: str | None,
    raw_body: bytes,
) -> bool:
    """Fail-closed Meta Cloud API `X-Hub-Signature-256` verifier."""
    if not app_secret or not signature_header:
        return False
    expected = "sha256=" + hmac.new(
        app_secret.encode("utf-8"), raw_body, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header.strip())


class WhatsAppService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._settings = get_settings()

    async def is_opted_out(self, phone: str) -> bool:
        norm = normalize_phone(phone)
        res = await self._db.execute(
            select(WhatsAppOptOut).where(
                WhatsAppOptOut.phone_number == norm,
                WhatsAppOptOut.resumed_at.is_(None),
            )
        )
        return res.scalars().first() is not None

    async def record_opt_out(self, phone: str) -> WhatsAppOptOut:
        norm = normalize_phone(phone)
        now = datetime.now(timezone.utc)
        try:
            async with self._db.begin_nested():
                rec = WhatsAppOptOut(phone_number=norm, opted_out_at=now, resumed_at=None)
                self._db.add(rec)
                await self._db.flush()
                return rec
        except IntegrityError:
            res = await self._db.execute(
                select(WhatsAppOptOut).where(WhatsAppOptOut.phone_number == norm)
            )
            existing = res.scalars().first()
            if existing is None:
                raise
            existing.opted_out_at = now
            existing.resumed_at = None
            await self._db.flush()
            return existing

    async def record_opt_in(self, phone: str) -> WhatsAppOptOut | None:
        norm = normalize_phone(phone)
        res = await self._db.execute(
            select(WhatsAppOptOut).where(WhatsAppOptOut.phone_number == norm)
        )
        existing = res.scalars().first()
        if existing is None:
            return None
        existing.resumed_at = datetime.now(timezone.utc)
        await self._db.flush()
        return existing

    async def is_duplicate_inbound_message(self, message_id: str | None) -> bool:
        if not message_id:
            return False
        res = await self._db.execute(
            select(WhatsAppNotificationLog).where(
                WhatsAppNotificationLog.event_type == "inbound_command_reply",
                WhatsAppNotificationLog.provider_message_id == message_id,
            )
        )
        return res.scalars().first() is not None

    async def resolve_phone_identity(self, phone: str) -> dict:
        """
        Bind an inbound phone number to verified Users and all authorised patient links.
        Never picks an arbitrary single patient with `.limit(1)` when multiple links exist.
        """
        norm = normalize_phone(phone)
        res = await self._db.execute(
            select(User).where(User.phone_number == norm, User.is_active.is_(True))
        )
        users = res.scalars().all()
        if not users:
            return {"bound": False, "role": None, "patient_ids": [], "has_consent": False}

        patient_ids: list[uuid.UUID] = []
        roles: list[str] = []

        for user in users:
            if user.role == UserRole.PATIENT:
                pat_res = await self._db.execute(select(Patient).where(Patient.user_id == user.id))
                pat = pat_res.scalars().first()
                if pat:
                    patient_ids.append(pat.id)
                    roles.append("patient")
            elif user.role == UserRole.CAREGIVER:
                cg_res = await self._db.execute(
                    select(CaregiverPatient).where(CaregiverPatient.caregiver_id == user.id)
                )
                links = cg_res.scalars().all()
                for link in links:
                    patient_ids.append(link.patient_id)
                if links:
                    roles.append("caregiver")
            elif user.role == UserRole.DOCTOR:
                doc_res = await self._db.execute(
                    select(DoctorProfile).where(DoctorProfile.user_id == user.id)
                )
                profile = doc_res.scalars().first()
                if profile:
                    conn_res = await self._db.execute(
                        select(DoctorPatientConnection).where(
                            DoctorPatientConnection.doctor_profile_id == profile.id,
                            DoctorPatientConnection.status == ConnectionStatus.ACTIVE,
                        )
                    )
                    for conn in conn_res.scalars().all():
                        c_res = await self._db.execute(
                            select(ConsentRecord).where(
                                ConsentRecord.patient_id == conn.patient_id,
                                ConsentRecord.recipient_user_id == user.id,
                                ConsentRecord.scope == ConsentScope.ADHERENCE,
                                ConsentRecord.revoked_at.is_(None),
                            )
                        )
                        if c_res.scalars().first():
                            patient_ids.append(conn.patient_id)
                            roles.append("doctor")

        unique_pids = list(dict.fromkeys(patient_ids))
        return {
            "bound": True,
            "role": roles[0] if roles else users[0].role.value.lower(),
            "patient_ids": unique_pids,
            "has_consent": len(unique_pids) > 0,
        }

    async def send_message(
        self,
        *,
        patient_id: uuid.UUID | None,
        recipient_phone: str,
        recipient_role: str,
        event_type: str,
        message_body: str = "",
        command_or_template: str | None = None,
        template_name: str | None = None,
        template_params: list[str] | None = None,
        language: str = "en",
        idempotency_key: str | None = None,
        inbound_message_id: str | None = None,
        skip_outbound_dispatch: bool = False,
    ) -> WhatsAppNotificationLog:
        norm_phone = normalize_phone(recipient_phone)
        resolved_template = template_name or command_or_template or event_type
        resolved_params = template_params or []
        audit_summary = message_body or f"[template:{resolved_template}]"

        if idempotency_key is None and patient_id is not None and not skip_outbound_dispatch:
            window = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H")
            idempotency_key = f"{patient_id}:{event_type}:{window}"

        # 1. Reply-only recording path (inbound 24h window reply sent by n8n)
        if skip_outbound_dispatch:
            log = WhatsAppNotificationLog(
                patient_id=patient_id,
                idempotency_key=None,
                recipient_phone=norm_phone,
                recipient_role=recipient_role,
                event_type=event_type,
                command_or_template=resolved_template,
                message_body=audit_summary,
                delivery_status=WhatsAppDeliveryStatus.REPLY_SENT.value,
                provider_message_id=inbound_message_id,
            )
            self._db.add(log)
            await self._db.flush()
            return log

        # 2. Idempotency check before insert
        if idempotency_key:
            dup_res = await self._db.execute(
                select(WhatsAppNotificationLog).where(
                    WhatsAppNotificationLog.idempotency_key == idempotency_key,
                    WhatsAppNotificationLog.recipient_phone == norm_phone,
                    WhatsAppNotificationLog.delivery_status != WhatsAppDeliveryStatus.FAILED.value,
                )
            )
            existing = dup_res.scalars().first()
            if existing is not None:
                return existing

        # 3. Pre-send STOP opt-out check
        if await self.is_opted_out(norm_phone):
            log = WhatsAppNotificationLog(
                patient_id=patient_id,
                idempotency_key=None,
                recipient_phone=norm_phone,
                recipient_role=recipient_role,
                event_type=event_type,
                command_or_template=resolved_template,
                message_body=audit_summary,
                delivery_status=WhatsAppDeliveryStatus.SKIPPED_OPTED_OUT.value,
            )
            self._db.add(log)
            await self._db.flush()
            return log

        n8n_url = self._settings.N8N_WEBHOOK_URL
        n8n_secret = self._settings.N8N_OUTBOUND_HMAC_SECRET
        phone_id = self._settings.WHATSAPP_PHONE_NUMBER_ID
        token = self._settings.WHATSAPP_ACCESS_TOKEN

        # 4. Race-safe insert of `queued` / `dry_run` log row
        initial_status = (
            WhatsAppDeliveryStatus.QUEUED.value
            if n8n_url
            else WhatsAppDeliveryStatus.DRY_RUN.value
        )
        log = WhatsAppNotificationLog(
            patient_id=patient_id,
            idempotency_key=idempotency_key,
            recipient_phone=norm_phone,
            recipient_role=recipient_role,
            event_type=event_type,
            command_or_template=resolved_template,
            message_body=audit_summary,
            delivery_status=initial_status,
        )
        try:
            async with self._db.begin_nested():
                self._db.add(log)
                await self._db.flush()
        except IntegrityError:
            dup_res = await self._db.execute(
                select(WhatsAppNotificationLog).where(
                    WhatsAppNotificationLog.idempotency_key == idempotency_key,
                    WhatsAppNotificationLog.recipient_phone == norm_phone,
                    WhatsAppNotificationLog.delivery_status != WhatsAppDeliveryStatus.FAILED.value,
                )
            )
            existing = dup_res.scalars().first()
            if existing is not None:
                return existing
            raise

        # 5. Commit `queued` row BEFORE network I/O so callbacks never miss it
        if n8n_url:
            await self._db.commit()

            payload = {
                "idempotency_key": idempotency_key,
                "log_id": str(log.id),
                "recipient_phone": norm_phone,
                "recipient_role": recipient_role,
                "event_type": event_type,
                "template_name": resolved_template,
                "template_params": resolved_params,
                "language": language,
            }
            raw_body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
            ts = str(int(time.time()))
            headers = {"Content-Type": "application/json", "X-N8N-Timestamp": ts}
            if n8n_secret:
                headers["X-N8N-Signature"] = sign_n8n_payload(n8n_secret, ts, raw_body)

            last_error: str | None = None
            accepted = False
            client = _get_http_client()
            for attempt in range(2):
                try:
                    resp = await client.post(n8n_url, content=raw_body, headers=headers)
                    if resp.status_code in (200, 201, 202, 204):
                        accepted = True
                        break
                    last_error = f"http_{resp.status_code}"
                    if resp.status_code < 500:
                        break
                except httpx.HTTPError as exc:
                    last_error = type(exc).__name__
                    logger.warning("n8n dispatch attempt %d failed (%s)", attempt + 1, last_error)

            if not accepted:
                log.delivery_status = WhatsAppDeliveryStatus.FAILED.value
                log.error_code = last_error or "n8n_unreachable"
                await self._db.commit()
            return log

        # 6. Direct Meta Cloud API fallback (template payload, never placeholder free text)
        if phone_id and token:
            api_ver = self._settings.WHATSAPP_API_VERSION
            url = f"https://graph.facebook.com/{api_ver}/{phone_id}/messages"
            components = (
                [
                    {
                        "type": "body",
                        "parameters": [{"type": "text", "text": p} for p in resolved_params],
                    }
                ]
                if resolved_params
                else []
            )
            payload = {
                "messaging_product": "whatsapp",
                "to": norm_phone,
                "type": "template",
                "template": {
                    "name": resolved_template,
                    "language": {"code": language},
                    **({"components": components} if components else {}),
                },
            }
            try:
                resp = await _get_http_client().post(
                    url,
                    json=payload,
                    headers={"Authorization": f"Bearer {token}"},
                )
                if resp.status_code in (200, 201):
                    data = resp.json()
                    msgs = data.get("messages") or []
                    log.provider_message_id = msgs[0].get("id") if msgs else None
                    log.delivery_status = WhatsAppDeliveryStatus.SENT.value
                else:
                    log.delivery_status = WhatsAppDeliveryStatus.FAILED.value
                    log.error_code = f"meta_http_{resp.status_code}"
                    logger.warning("WhatsApp Cloud API returned %s", resp.status_code)
            except httpx.HTTPError as exc:
                log.delivery_status = WhatsAppDeliveryStatus.FAILED.value
                log.error_code = type(exc).__name__
                logger.warning("WhatsApp send failed (%s)", log.error_code)
            await self._db.flush()
        else:
            logger.warning(
                "WhatsApp outbound in dry_run mode (neither N8N_WEBHOOK_URL nor Meta credentials configured)"
            )

        return log

    async def apply_delivery_callback(
        self,
        *,
        log_id: uuid.UUID,
        status: str,
        provider_message_id: str | None = None,
        error_code: str | None = None,
    ) -> WhatsAppNotificationLog | None:
        if status not in CALLBACK_ALLOWED_STATUSES:
            raise ValueError(f"Invalid callback status: {status}")

        res = await self._db.execute(
            select(WhatsAppNotificationLog).where(WhatsAppNotificationLog.id == log_id)
        )
        log = res.scalars().first()
        if not log:
            return None

        # Bind callback to stored provider_message_id if already known
        if (
            log.provider_message_id
            and provider_message_id
            and log.provider_message_id != provider_message_id
        ):
            raise ValueError("Mismatched provider_message_id for log_id")

        if provider_message_id and not log.provider_message_id:
            log.provider_message_id = provider_message_id

        # Terminal failed state cannot be overwritten
        if log.delivery_status == WhatsAppDeliveryStatus.FAILED.value:
            return log

        # Failed transition only allowed from queued or sent
        if status == WhatsAppDeliveryStatus.FAILED.value:
            if log.delivery_status in (
                WhatsAppDeliveryStatus.QUEUED.value,
                WhatsAppDeliveryStatus.SENT.value,
            ):
                log.delivery_status = WhatsAppDeliveryStatus.FAILED.value
                log.error_code = error_code
                await self._db.flush()
            return log

        # Monotonic forward progression only (queued < sent < delivered < read)
        current_rank = DELIVERY_STATUS_RANK.get(log.delivery_status, 0)
        incoming_rank = DELIVERY_STATUS_RANK.get(status, 0)
        if incoming_rank > current_rank:
            log.delivery_status = status
            if error_code is not None:
                log.error_code = error_code
            await self._db.flush()

        return log

    def build_command_reply(
        self,
        raw_text: str,
        *,
        identity: dict | None = None,
    ) -> WhatsAppCommandResult:
        """
        Parse restricted interactive commands without ever modifying clinical
        medication records or treatment schedules.
        """
        first_token = (raw_text or "").strip().split()[0] if raw_text and raw_text.strip() else "HELP"
        cleaned_cmd = re.sub(r"[^A-Za-z]", "", first_token).upper() or "HELP"
        if cleaned_cmd in STOP_KEYWORDS:
            cmd = "STOP"
        elif cleaned_cmd in SUPPORTED_COMMANDS:
            cmd = cleaned_cmd
        else:
            cmd = "HELP"

        bound = bool(identity and identity.get("bound") and identity.get("has_consent"))

        if cmd == "STATUS":
            if bound:
                return WhatsAppCommandResult(
                    cmd,
                    "CogniCompanion Care: Your linked care summary is up to date in the "
                    "authorised portal. Reply HELP for commands or STOP to pause alerts.",
                )
            return WhatsAppCommandResult(
                cmd,
                "CogniCompanion Care: Register your phone number in the CogniCompanion portal "
                "to link your care profile. Reply HELP for commands.",
            )
        if cmd == "REPORT":
            return WhatsAppCommandResult(
                cmd,
                "CogniCompanion Care: Open your authorised CogniCompanion portal to "
                "view or print the latest adherence and safety report.",
            )
        if cmd == "APPOINTMENT":
            return WhatsAppCommandResult(
                cmd,
                "CogniCompanion Care: Check upcoming confirmed appointments in your "
                "authorised CogniCompanion portal.",
            )
        if cmd == "STOP":
            return WhatsAppCommandResult(
                cmd,
                "CogniCompanion Care: WhatsApp alert opt-out saved. You will no longer "
                "receive automated alerts unless you re-enable them in CogniCompanion settings.",
            )
        return WhatsAppCommandResult(
            "HELP",
            "CogniCompanion Commands: STATUS, REPORT, APPOINTMENT, HELP, STOP. "
            "For emergencies, contact local emergency services immediately.",
        )
