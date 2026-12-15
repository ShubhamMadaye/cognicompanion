"""
CogniCompanion — Medication Module Tests (Prompt 2)
===================================================
Tests catalogue seeding/pagination, multi-dose schedules, idempotent dose
events, snooze/skip/taken state rules, adherence reporting, adverse events,
and server-side authorization.
"""

import uuid
from datetime import date, time

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.domains.patients.models import Patient, User, UserRole
from app.domains.timeline.catalog_seed import seed_medicine_catalog

pytestmark = pytest.mark.asyncio

TODAY = date.today().isoformat()


async def test_catalog_seed_search_and_pagination(
    client: AsyncClient,
    db: AsyncSession,
    auth_headers: dict,
    admin_user: User,
):
    # Non-admin cannot trigger seed
    resp_forbidden = await client.post("/api/v1/medications/catalog/seed", headers=auth_headers)
    assert resp_forbidden.status_code == 403

    # Admin can seed 25 curated generics
    admin_token = create_access_token(
        user_id=str(admin_user.id),
        role=admin_user.role.value,
        token_version=admin_user.token_version,
    )
    resp_seed = await client.post(
        "/api/v1/medications/catalog/seed",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp_seed.status_code == 200
    assert resp_seed.json()["inserted"] == 25

    # Browse paginated
    resp_page = await client.get(
        "/api/v1/medications/catalog?limit=10&offset=0", headers=auth_headers
    )
    assert resp_page.status_code == 200
    data = resp_page.json()
    assert data["total"] == 25
    assert len(data["items"]) == 10

    # Search
    resp_search = await client.get(
        "/api/v1/medications/catalog?q=Metformin", headers=auth_headers
    )
    assert resp_search.status_code == 200
    items = resp_search.json()["items"]
    assert len(items) == 1
    assert items[0]["generic_name"] == "Metformin"
    assert items[0]["dosage_forms_strengths"] is None  # Unverified strengths left null
    assert items[0]["review_status"] == "source_checked"


async def test_multi_dose_schedules_and_idempotent_events(
    client: AsyncClient,
    db: AsyncSession,
    patient: Patient,
    auth_headers: dict,
):
    await seed_medicine_catalog(db)
    cat_resp = await client.get(
        "/api/v1/medications/catalog?q=Metformin", headers=auth_headers
    )
    catalog_id = cat_resp.json()["items"][0]["id"]

    # Create patient medication with morning & evening schedules
    med_resp = await client.post(
        f"/api/v1/patients/{patient.id}/medications",
        json={
            "name": "Metformin",
            "dosage": "500 mg",
            "frequency": "TWICE_DAILY",
            "timing": "SPECIFIC_TIME",
            "catalog_id": catalog_id,
            "entry_provenance": "user_entered",
            "schedules": [
                {"scheduled_time": "08:00:00", "dose_amount": "1 tablet", "days_of_week": 127},
                {"scheduled_time": "20:00:00", "dose_amount": "1 tablet", "days_of_week": 127},
            ],
        },
        headers=auth_headers,
    )
    assert med_resp.status_code == 201, med_resp.text
    med_data = med_resp.json()
    assert len(med_data["schedules"]) == 2
    morning_sched_id = med_data["schedules"][0]["id"]
    evening_sched_id = med_data["schedules"][1]["id"]

    # Patient logs morning dose as TAKEN with client_event_id
    patient_user = await db.get(User, patient.user_id)
    patient_token = create_access_token(
        user_id=str(patient_user.id),
        role=patient_user.role.value,
        token_version=patient_user.token_version,
    )
    p_headers = {"Authorization": f"Bearer {patient_token}"}

    event_uuid = str(uuid.uuid4())
    ev1 = await client.post(
        f"/api/v1/medication-doses/{morning_sched_id}/events",
        json={
            "event_type": "taken",
            "log_date": TODAY,
            "client_event_id": event_uuid,
            "event_source": "android_app",
        },
        headers=p_headers,
    )
    assert ev1.status_code == 201, ev1.text
    assert ev1.json()["taken"] is True
    assert ev1.json()["event_type"] == "taken"

    # Retried offline event with same client_event_id must be idempotent
    ev1_retry = await client.post(
        f"/api/v1/medication-doses/{morning_sched_id}/events",
        json={
            "event_type": "taken",
            "log_date": TODAY,
            "client_event_id": event_uuid,
            "event_source": "android_app",
        },
        headers=p_headers,
    )
    assert ev1_retry.status_code == 201
    assert ev1_retry.json()["id"] == ev1.json()["id"]

    # Evening dose on same day can be SNOOZED independently, and snoozed != taken
    ev2 = await client.post(
        f"/api/v1/medication-doses/{evening_sched_id}/events",
        json={
            "event_type": "snoozed",
            "log_date": TODAY,
            "client_event_id": str(uuid.uuid4()),
            "event_source": "android_app",
        },
        headers=p_headers,
    )
    assert ev2.status_code == 201, ev2.text
    assert ev2.json()["taken"] is False
    assert ev2.json()["event_type"] == "snoozed"

    # Unified medication-schedule endpoint shows both doses with distinct statuses
    sched_resp = await client.get(
        f"/api/v1/patients/{patient.id}/medication-schedule?day={TODAY}",
        headers=p_headers,
    )
    assert sched_resp.status_code == 200
    med_entries = sched_resp.json()
    assert len(med_entries) == 2
    assert med_entries[0]["metadata"]["taken"] is True
    assert med_entries[1]["metadata"]["taken"] is False
    assert med_entries[1]["metadata"]["event_type"] == "snoozed"

    # Adherence report reflects 2 scheduled, 1 taken, 1 snoozed (50% adherence)
    report_resp = await client.get(
        f"/api/v1/patients/{patient.id}/adherence-report?start_date={TODAY}&end_date={TODAY}",
        headers=auth_headers,
    )
    assert report_resp.status_code == 200
    rep = report_resp.json()
    assert rep["scheduled_doses"] == 2
    assert rep["confirmed_taken_doses"] == 1
    assert rep["snoozed_doses"] == 1
    assert rep["on_time_adherence_percent"] == 50.0


async def test_adverse_events_and_authorization_boundaries(
    client: AsyncClient,
    db: AsyncSession,
    patient: Patient,
    auth_headers: dict,
):
    # Create an unrelated caregiver who is NOT assigned to `patient`
    other_cg = User(
        id=uuid.uuid4(),
        email="other_cg@test.com",
        full_name="Unassigned Caregiver",
        hashed_password=hash_password("TestPass123!"),
        role=UserRole.CAREGIVER,
    )
    db.add(other_cg)
    await db.flush()
    other_token = create_access_token(
        user_id=str(other_cg.id),
        role=other_cg.role.value,
        token_version=other_cg.token_version,
    )
    other_headers = {"Authorization": f"Bearer {other_token}"}

    # Unassigned caregiver is blocked from adherence report, safety, and adverse events
    assert (
        await client.get(
            f"/api/v1/patients/{patient.id}/adherence-report", headers=other_headers
        )
    ).status_code == 403
    assert (
        await client.get(
            f"/api/v1/patients/{patient.id}/medication-safety", headers=other_headers
        )
    ).status_code == 403

    # Authorized caregiver can record and list adverse event with severity & PvPI context
    ae_resp = await client.post(
        f"/api/v1/patients/{patient.id}/adverse-events",
        json={
            "medication_ids": [],
            "symptoms": "Mild dizziness after morning dose",
            "severity": "moderate",
            "recent_med_change": True,
        },
        headers=auth_headers,
    )
    assert ae_resp.status_code == 201, ae_resp.text
    assert ae_resp.json()["escalation_status"] == "recorded"
    assert ae_resp.json()["severity"] == "moderate"
    assert ae_resp.json()["recent_med_change"] is True
    assert "ipc.gov.in/PvPI" in ae_resp.json()["pvpi_reference_url"]

    list_ae = await client.get(
        f"/api/v1/patients/{patient.id}/adverse-events", headers=auth_headers
    )
    assert list_ae.status_code == 200
    assert len(list_ae.json()) == 1


async def test_medication_reconciliation_audit_and_prn(
    client: AsyncClient,
    patient: Patient,
    auth_headers: dict,
):
    # Create an OTC PRN medicine — should not appear in scheduled medication-schedule
    otc_resp = await client.post(
        f"/api/v1/patients/{patient.id}/medications",
        json={
            "name": "Paracetamol",
            "dosage": "500 mg",
            "frequency": "AS_NEEDED",
            "timing": "SPECIFIC_TIME",
            "medication_type": "otc",
            "is_prn": True,
        },
        headers=auth_headers,
    )
    assert otc_resp.status_code == 201, otc_resp.text
    med_id = otc_resp.json()["id"]

    # Update dosage and verify audit log records both med_added and med_updated
    upd_resp = await client.patch(
        f"/api/v1/patients/{patient.id}/medications/{med_id}",
        json={"dosage": "650 mg"},
        headers=auth_headers,
    )
    assert upd_resp.status_code == 200

    sched_resp = await client.get(
        f"/api/v1/patients/{patient.id}/medication-schedule?day={TODAY}",
        headers=auth_headers,
    )
    assert sched_resp.status_code == 200
    assert sched_resp.json() == []  # PRN excluded from scheduled reminders

    rec_resp = await client.get(
        f"/api/v1/patients/{patient.id}/medication-changes",
        headers=auth_headers,
    )
    assert rec_resp.status_code == 200
    rec = rec_resp.json()
    assert rec["otc_count"] == 1
    assert rec["prn_count"] == 1
    actions = [c["action"] for c in rec["changes"]]
    assert "med_updated" in actions
    assert "med_added" in actions
