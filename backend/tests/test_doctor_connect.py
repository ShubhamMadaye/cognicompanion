"""
CogniCompanion — Doctor Connect, Consent, Appointments & WhatsApp Tests
========================================================================
Tests doctor verification & discovery, patient-owned connections & invites,
granular consent grant/revocation enforcement, appointments & consultation
notes, and WhatsApp dry-run notifications + webhook commands.
"""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import uuid

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings

from app.core.security import create_access_token, hash_password
from app.domains.patients.models import Patient, User, UserRole
from app.domains.timeline.models import Medication, MedicationFrequency, MedicationTiming

pytestmark = pytest.mark.asyncio


def _auth_header(user: User) -> dict[str, str]:
    token = create_access_token(
        user_id=str(user.id),
        role=user.role.value,
        token_version=user.token_version,
    )
    return {"Authorization": f"Bearer {token}"}


async def test_doctor_connect_consent_appointments_and_whatsapp(
    client: AsyncClient,
    db: AsyncSession,
    patient: Patient,
    admin_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    settings = get_settings()
    monkeypatch.setattr(settings, "N8N_WEBHOOK_URL", "")
    # 1. Create a doctor user and profile (initially PENDING)
    doc_user = User(
        id=uuid.uuid4(),
        email="dr.sharma@test.com",
        full_name="Dr. Asha Sharma",
        hashed_password=hash_password("TestPass123!"),
        role=UserRole.DOCTOR,
    )
    db.add(doc_user)
    await db.flush()

    doc_headers = _auth_header(doc_user)
    admin_headers = _auth_header(admin_user)

    patient_user = await db.get(User, patient.user_id)
    assert patient_user is not None, "Patient user not found in database"
    pat_headers = _auth_header(patient_user)

    prof_resp = await client.post(
        "/api/v1/doctors/profile",
        json={
            "full_name": "Dr. Asha Sharma",
            "qualifications": "MD Geriatrics",
            "speciality": "Geriatric Medicine",
            "clinic_name": "Care Senior Clinic",
            "city": "Pune",
            "languages": ["en", "hi", "mr"],
        },
        headers=doc_headers,
    )
    assert prof_resp.status_code == 200, prof_resp.text
    doc_profile_id = prof_resp.json()["id"]
    assert prof_resp.json()["verification_status"] == "PENDING"

    # Unverified doctor does not appear in discovery
    disc_before = await client.get("/api/v1/doctors", headers=pat_headers)
    assert disc_before.status_code == 200
    assert disc_before.json() == []

    # Admin verifies the doctor
    ver_resp = await client.patch(
        f"/api/v1/doctors/{doc_profile_id}/verify",
        json={"verification_status": "VERIFIED"},
        headers=admin_headers,
    )
    assert ver_resp.status_code == 200
    assert ver_resp.json()["verification_status"] == "VERIFIED"

    # Verified doctor now appears in discovery
    disc_after = await client.get("/api/v1/doctors?city=Pune", headers=pat_headers)
    assert len(disc_after.json()) == 1

    # 2. Patient requests connection & doctor accepts
    conn_resp = await client.post(
        f"/api/v1/patients/{patient.id}/doctor-connections",
        json={"doctor_profile_id": doc_profile_id},
        headers=pat_headers,
    )
    assert conn_resp.status_code == 201, conn_resp.text
    conn_id = conn_resp.json()["id"]
    assert conn_resp.json()["status"] == "pending"

    acc_resp = await client.post(
        f"/api/v1/doctor/connections/{conn_id}/respond",
        json={"accept": True},
        headers=doc_headers,
    )
    assert acc_resp.status_code == 200
    assert acc_resp.json()["status"] == "active"

    # Add a medication for the patient
    db.add(
        Medication(
            patient_id=patient.id,
            name="Amlodipine",
            dosage="5 mg",
            frequency=MedicationFrequency.ONCE_DAILY,
            timing=MedicationTiming.AFTER_BREAKFAST,
        )
    )
    await db.flush()

    # Without consent, doctor gets 403 on patient summary
    sum_no_consent = await client.get(
        f"/api/v1/doctor/patients/{patient.id}/summary", headers=doc_headers
    )
    assert sum_no_consent.status_code == 403

    # 3. Patient grants medications + appointments consent (not adverse_events)
    grant_resp = await client.post(
        f"/api/v1/patients/{patient.id}/consents",
        json={
            "recipient_user_id": str(doc_user.id),
            "recipient_type": "doctor",
            "scopes": ["medications", "appointments"],
        },
        headers=pat_headers,
    )
    assert grant_resp.status_code == 201
    med_consent_id = grant_resp.json()[0]["id"]

    # Doctor sees medications, NOT adverse_events
    sum_with_consent = await client.get(
        f"/api/v1/doctor/patients/{patient.id}/summary", headers=doc_headers
    )
    assert sum_with_consent.status_code == 200
    summary = sum_with_consent.json()
    assert len(summary["medications"]) == 1
    assert summary["adverse_events"] is None

    # 4. Appointment & Consultation Note
    appt_resp = await client.post(
        f"/api/v1/patients/{patient.id}/appointments",
        json={
            "doctor_profile_id": doc_profile_id,
            "requested_datetime": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
            "reason": "Routine blood pressure review",
        },
        headers=pat_headers,
    )
    assert appt_resp.status_code == 201
    appt_id = appt_resp.json()["id"]

    conf_resp = await client.patch(
        f"/api/v1/doctor/appointments/{appt_id}",
        json={"status": "confirmed"},
        headers=doc_headers,
    )
    assert conf_resp.status_code == 200
    assert conf_resp.json()["status"] == "confirmed"

    note_resp = await client.post(
        f"/api/v1/doctor/patients/{patient.id}/consultations",
        json={
            "appointment_id": appt_id,
            "notes": "BP stable. Continue current monitoring.",
            "follow_up_instructions": "Check BP twice weekly.",
        },
        headers=doc_headers,
    )
    assert note_resp.status_code == 201

    # 5. Revoking consent removes access immediately
    rev_resp = await client.post(
        f"/api/v1/patients/{patient.id}/consents/{med_consent_id}/revoke",
        headers=pat_headers,
    )
    assert rev_resp.status_code == 200
    assert rev_resp.json()["revoked_at"] is not None

    sum_after_revoke = await client.get(
        f"/api/v1/doctor/patients/{patient.id}/summary", headers=doc_headers
    )
    assert sum_after_revoke.status_code == 200
    assert sum_after_revoke.json()["medications"] is None

    # 6. Invite unregistered family doctor + WhatsApp dry-run + webhook command
    inv_resp = await client.post(
        f"/api/v1/patients/{patient.id}/doctor-connections/invite",
        json={"doctor_name": "Dr. Mehta", "doctor_phone": "+919876543210"},
        headers=pat_headers,
    )
    assert inv_resp.status_code == 201
    assert inv_resp.json()["status"] == "invited"

    wa_logs = await client.get(
        f"/api/v1/patients/{patient.id}/whatsapp/logs", headers=pat_headers
    )
    assert wa_logs.status_code == 200
    assert len(wa_logs.json()) == 1
    assert wa_logs.json()[0]["delivery_status"] == "dry_run"

    import hashlib
    import hmac
    import json

    settings = get_settings()
    monkeypatch.setattr(settings, "WHATSAPP_APP_SECRET", "meta-test-secret")

    wh_raw = json.dumps(
        {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "messages": [
                                    {"id": "wamid.in1", "from": "+919876543210", "text": {"body": "STATUS"}}
                                ]
                            }
                        }
                    ]
                }
            ]
        }
    ).encode("utf-8")
    wh_sig = "sha256=" + hmac.new(b"meta-test-secret", wh_raw, hashlib.sha256).hexdigest()

    wh_resp = await client.post(
        "/api/v1/whatsapp/webhook",
        content=wh_raw,
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": wh_sig},
    )
    assert wh_resp.status_code == 200
    assert wh_resp.json()["processed"] == 1


async def test_n8n_whatsapp_bridge(
    client: AsyncClient,
    db: AsyncSession,
    patient: Patient,
    monkeypatch: pytest.MonkeyPatch,
):
    """
    Verify hardened n8n WhatsApp bridge:
      - Template-only outbound payload (no free-form message_body sent to n8n)
      - Directional HMAC-SHA256 + timestamp signing
      - Async queued -> callback status lifecycle
      - Idempotency key deduplication
      - STOP opt-out persistence & pre-send suppression
      - Phone-to-user binding & Meta signature verification
    """
    import hashlib
    import hmac
    import json
    import time

    from app.domains.doctor_connect.whatsapp_service import sign_n8n_payload

    settings = get_settings()
    monkeypatch.setattr(settings, "N8N_WEBHOOK_URL", "https://n8n.example.test/webhook/wa")
    monkeypatch.setattr(settings, "N8N_OUTBOUND_HMAC_SECRET", "outbound-hmac-secret")
    monkeypatch.setattr(settings, "N8N_INBOUND_HMAC_SECRET", "inbound-hmac-secret")
    monkeypatch.setattr(settings, "WHATSAPP_APP_SECRET", "meta-app-secret")

    captured: list[dict] = []
    mock_status_code = 200

    class _MockResponse:
        def __init__(self, code: int):
            self.status_code = code
            self.headers = {"content-type": "application/json"}

        @staticmethod
        def json():
            return {"status": "accepted"}

    orig_post = httpx.AsyncClient.post

    async def _mock_post(self, url, *, content=None, json=None, headers=None, **kwargs):
        if str(url).startswith("https://n8n.example.test"):
            captured.append({"url": str(url), "content": content, "headers": headers})
            return _MockResponse(mock_status_code)
        return await orig_post(self, url, content=content, json=json, headers=headers, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "post", _mock_post)

    pat_user = await db.get(User, patient.user_id)
    assert pat_user is not None
    pat_user.phone_number = "+919800000001"
    await db.flush()
    pat_headers = _auth_header(pat_user)

    # 1. Outbound template alert -> queued, template-only payload, HMAC signed
    idem_key = f"{patient.id}:missed_dose:2026-12-04T10"
    out_resp = await client.post(
        f"/api/v1/patients/{patient.id}/whatsapp/notify",
        json={
            "recipient_phone": "+919800000001",
            "recipient_role": "caregiver",
            "event_type": "missed_dose",
            "template_name": "caregiver_adherence_alert",
            "template_params": ["Patient A"],
            "language": "en",
            "idempotency_key": idem_key,
        },
        headers=pat_headers,
    )
    assert out_resp.status_code == 201
    log_data = out_resp.json()
    assert log_data["delivery_status"] == "queued"
    assert len(captured) == 1

    sent_payload = json.loads(captured[0]["content"].decode("utf-8"))
    assert "message_body" not in sent_payload
    assert sent_payload["template_name"] == "caregiver_adherence_alert"
    assert sent_payload["template_params"] == ["Patient A"]
    assert sent_payload["idempotency_key"] == idem_key
    assert sent_payload["log_id"] == log_data["id"]

    ts_hdr = captured[0]["headers"]["X-N8N-Timestamp"]
    sig_hdr = captured[0]["headers"]["X-N8N-Signature"]
    assert sig_hdr == sign_n8n_payload("outbound-hmac-secret", ts_hdr, captured[0]["content"])

    # 2. Idempotency: duplicate notify with same key does not re-dispatch to n8n
    dup_resp = await client.post(
        f"/api/v1/patients/{patient.id}/whatsapp/notify",
        json={
            "recipient_phone": "+919800000001",
            "recipient_role": "caregiver",
            "event_type": "missed_dose",
            "template_name": "caregiver_adherence_alert",
            "template_params": ["Patient A"],
            "idempotency_key": idem_key,
        },
        headers=pat_headers,
    )
    assert dup_resp.status_code == 201
    assert dup_resp.json()["id"] == log_data["id"]
    assert len(captured) == 1

    # 3. Async delivery callback: monotonic progression & provider_message_id binding
    cb_raw = json.dumps(
        {
            "log_id": log_data["id"],
            "status": "delivered",
            "provider_message_id": "wamid.HBgM123",
            "error_code": None,
        }
    ).encode("utf-8")
    cb_ts = str(int(time.time()))
    cb_sig = sign_n8n_payload("inbound-hmac-secret", cb_ts, cb_raw)

    # Wrong signature -> 401
    bad_cb = await client.post(
        "/api/v1/whatsapp/n8n/callback",
        content=cb_raw,
        headers={"Content-Type": "application/json", "X-N8N-Timestamp": cb_ts, "X-N8N-Signature": "sha256=bad"},
    )
    assert bad_cb.status_code == 401

    # Cross-direction secret (outbound secret used on inbound callback) -> 401
    cross_sig = sign_n8n_payload("outbound-hmac-secret", cb_ts, cb_raw)
    cross_cb = await client.post(
        "/api/v1/whatsapp/n8n/callback",
        content=cb_raw,
        headers={"Content-Type": "application/json", "X-N8N-Timestamp": cb_ts, "X-N8N-Signature": cross_sig},
    )
    assert cross_cb.status_code == 401

    ok_cb = await client.post(
        "/api/v1/whatsapp/n8n/callback",
        content=cb_raw,
        headers={"Content-Type": "application/json", "X-N8N-Timestamp": cb_ts, "X-N8N-Signature": cb_sig},
    )
    assert ok_cb.status_code == 200
    assert ok_cb.json()["delivery_status"] == "delivered"
    assert ok_cb.json()["provider_message_id"] == "wamid.HBgM123"

    # Late `sent` after `delivered` must NOT downgrade
    stale_raw = json.dumps(
        {"log_id": log_data["id"], "status": "sent", "provider_message_id": "wamid.HBgM123"}
    ).encode("utf-8")
    stale_sig = sign_n8n_payload("inbound-hmac-secret", cb_ts, stale_raw)
    stale_cb = await client.post(
        "/api/v1/whatsapp/n8n/callback",
        content=stale_raw,
        headers={"Content-Type": "application/json", "X-N8N-Timestamp": cb_ts, "X-N8N-Signature": stale_sig},
    )
    assert stale_cb.status_code == 200
    assert stale_cb.json()["delivery_status"] == "delivered"

    # Mismatched provider_message_id -> 409
    mismatch_raw = json.dumps(
        {"log_id": log_data["id"], "status": "read", "provider_message_id": "wamid.DIFFERENT"}
    ).encode("utf-8")
    mismatch_sig = sign_n8n_payload("inbound-hmac-secret", cb_ts, mismatch_raw)
    mismatch_cb = await client.post(
        "/api/v1/whatsapp/n8n/callback",
        content=mismatch_raw,
        headers={"Content-Type": "application/json", "X-N8N-Timestamp": cb_ts, "X-N8N-Signature": mismatch_sig},
    )
    assert mismatch_cb.status_code == 409

    # 4. Inbound STATUS with bound phone + Meta signature + dedupe
    meta_raw = '{"entry":[]}'
    meta_sig = "sha256=" + hmac.new(b"meta-app-secret", meta_raw.encode("utf-8"), hashlib.sha256).hexdigest()

    in_raw = json.dumps(
        {
            "sender_phone": "+91 98000 00001",
            "message_text": "STATUS",
            "message_id": "wamid.cmd.1",
            "raw_meta_body": meta_raw,
            "meta_signature": meta_sig,
        }
    ).encode("utf-8")
    in_ts = str(int(time.time()))
    in_sig = sign_n8n_payload("inbound-hmac-secret", in_ts, in_raw)

    ok_in = await client.post(
        "/api/v1/whatsapp/n8n/inbound",
        content=in_raw,
        headers={"Content-Type": "application/json", "X-N8N-Timestamp": in_ts, "X-N8N-Signature": in_sig},
    )
    assert ok_in.status_code == 200
    assert ok_in.json()["command"] == "STATUS"
    assert ok_in.json()["bound_to_user"] is True
    assert ok_in.json()["deduplicated"] is False
    assert "linked care summary" in ok_in.json()["reply_text"]

    # Duplicate inbound message_id is deduplicated
    dup_in = await client.post(
        "/api/v1/whatsapp/n8n/inbound",
        content=in_raw,
        headers={"Content-Type": "application/json", "X-N8N-Timestamp": in_ts, "X-N8N-Signature": in_sig},
    )
    assert dup_in.status_code == 200
    assert dup_in.json()["deduplicated"] is True

    # Expired timestamp rejected (401)
    old_ts = str(int(time.time()) - 600)
    old_sig = sign_n8n_payload("inbound-hmac-secret", old_ts, in_raw)
    expired_in = await client.post(
        "/api/v1/whatsapp/n8n/inbound",
        content=in_raw,
        headers={"Content-Type": "application/json", "X-N8N-Timestamp": old_ts, "X-N8N-Signature": old_sig},
    )
    assert expired_in.status_code == 401

    # 5. STOP! (with punctuation) persists opt-out and suppresses future outbound alerts; opt-in resumes
    stop_raw = json.dumps({"sender_phone": "9800000001", "message_text": "stop!"}).encode("utf-8")
    stop_ts = str(int(time.time()))
    stop_sig = sign_n8n_payload("inbound-hmac-secret", stop_ts, stop_raw)
    stop_resp = await client.post(
        "/api/v1/whatsapp/n8n/inbound",
        content=stop_raw,
        headers={"Content-Type": "application/json", "X-N8N-Timestamp": stop_ts, "X-N8N-Signature": stop_sig},
    )
    assert stop_resp.status_code == 200
    assert stop_resp.json()["command"] == "STOP"

    suppressed_resp = await client.post(
        f"/api/v1/patients/{patient.id}/whatsapp/notify",
        json={
            "recipient_phone": "+919800000001",
            "recipient_role": "caregiver",
            "event_type": "appointment_reminder",
            "template_name": "appointment_reminder",
            "idempotency_key": f"{patient.id}:appt:1",
        },
        headers=pat_headers,
    )
    assert suppressed_resp.status_code == 201
    assert suppressed_resp.json()["delivery_status"] == "skipped_opted_out"
    assert len(captured) == 1  # Not dispatched to n8n

    # Re-enable alerts via opt-in endpoint
    optin_resp = await client.post(
        f"/api/v1/patients/{patient.id}/whatsapp/opt-in",
        json={"phone_number": "9800000001"},
        headers=pat_headers,
    )
    assert optin_resp.status_code == 200
    assert optin_resp.json()["phone_number"] == "+919800000001"

    # 6. Invalid phone rejected (422) + n8n 500 failure marks log `failed` with error_code
    bad_phone_resp = await client.post(
        f"/api/v1/patients/{patient.id}/whatsapp/notify",
        json={
            "recipient_phone": "not-a-phone",
            "recipient_role": "caregiver",
            "event_type": "missed_dose",
            "template_name": "caregiver_adherence_alert",
        },
        headers=pat_headers,
    )
    assert bad_phone_resp.status_code == 422

    mock_status_code = 500
    fail_resp = await client.post(
        f"/api/v1/patients/{patient.id}/whatsapp/notify",
        json={
            "recipient_phone": "+919800000099",
            "recipient_role": "caregiver",
            "event_type": "missed_dose",
            "template_name": "caregiver_adherence_alert",
            "idempotency_key": f"{patient.id}:fail:1",
        },
        headers=pat_headers,
    )
    assert fail_resp.status_code == 201
    assert fail_resp.json()["delivery_status"] == "failed"
    assert fail_resp.json()["error_code"] == "http_500"
    assert len(captured) == 3  # 1 initial + 1 retry

    # 7. Empty secret fails closed (401)
    monkeypatch.setattr(settings, "N8N_INBOUND_HMAC_SECRET", "")
    empty_secret_in = await client.post(
        "/api/v1/whatsapp/n8n/inbound",
        content=in_raw,
        headers={"Content-Type": "application/json", "X-N8N-Timestamp": in_ts, "X-N8N-Signature": in_sig},
    )
    assert empty_secret_in.status_code == 401
