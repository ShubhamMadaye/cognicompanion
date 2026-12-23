"""
CogniCompanion — Deterministic Medication Safety Engine Tests (Prompt 3)
========================================================================
Uses synthetic ingredient identifiers to validate pure software logic
without inventing clinical interaction claims.
"""

from datetime import date, timedelta
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.patients.models import Patient
from app.domains.timeline.catalog_seed import seed_medicine_catalog
from app.domains.timeline.models import (
    Medication,
    MedicationFrequency,
    MedicationTiming,
    MedicineCatalog,
    MedicineSafetyRule,
    ReviewStatus,
    SafetyRuleType,
    SafetySeverity,
)
from app.domains.timeline.safety_engine import MedicationSafetyEngine

pytestmark = pytest.mark.asyncio


async def _add_catalog_item(
    db: AsyncSession, generic_name: str, ingredients: list[str]
) -> MedicineCatalog:
    item = MedicineCatalog(
        generic_name=generic_name,
        normalized_ingredients=ingredients,
        brand_names=[],
        clinical_area="Synthetic Test Area",
        therapeutic_class="Synthetic Class",
        source_verified=True,
        review_status=ReviewStatus.SOURCE_CHECKED,
        is_active=True,
    )
    db.add(item)
    await db.flush()
    return item


async def _add_patient_med(
    db: AsyncSession, patient_id: uuid.UUID, name: str, catalog_id: uuid.UUID | None = None
) -> Medication:
    med = Medication(
        patient_id=patient_id,
        catalog_id=catalog_id,
        name=name,
        frequency=MedicationFrequency.ONCE_DAILY,
        timing=MedicationTiming.AFTER_BREAKFAST,
    )
    db.add(med)
    await db.flush()
    return med


async def test_patient_with_no_medications(
    client: AsyncClient, patient: Patient, auth_headers: dict
):
    resp = await client.get(
        f"/api/v1/patients/{patient.id}/medication-safety", headers=auth_headers
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["alerts"] == []
    assert "not a clinical assessment" in data["disclaimer"]


async def test_same_ingredient_under_two_different_brand_names(
    db: AsyncSession, patient: Patient
):
    await seed_medicine_catalog(db)
    cat = await _add_catalog_item(db, "SynthGenericA", ["synth_ing_alpha"])
    await _add_patient_med(db, patient.id, "Brand X Alpha", cat.id)
    await _add_patient_med(db, patient.id, "Brand Y Alpha", cat.id)

    res = await MedicationSafetyEngine(db).evaluate_patient(patient.id)
    assert len(res.alerts) == 1
    alert = res.alerts[0]
    assert alert.rule_code == "DUPLICATE_ACTIVE_INGREDIENT"
    assert alert.category == "duplicate"
    assert len(alert.medicine_ids) == 2
    assert alert.evidence.review_status == ReviewStatus.UNREVIEWED
    assert "doctor or pharmacist" in alert.action.lower()


async def test_two_different_ingredients_with_no_configured_rule(
    db: AsyncSession, patient: Patient
):
    await seed_medicine_catalog(db)
    cat1 = await _add_catalog_item(db, "SynthMed1", ["synth_ing_one"])
    cat2 = await _add_catalog_item(db, "SynthMed2", ["synth_ing_two"])
    await _add_patient_med(db, patient.id, "Brand One", cat1.id)
    await _add_patient_med(db, patient.id, "Brand Two", cat2.id)

    res = await MedicationSafetyEngine(db).evaluate_patient(patient.id)
    assert res.alerts == []


async def test_verified_configured_interaction_rule(
    db: AsyncSession, patient: Patient
):
    await seed_medicine_catalog(db)
    cat1 = await _add_catalog_item(db, "SynthMedA", ["synth_ing_a"])
    cat2 = await _add_catalog_item(db, "SynthMedB", ["synth_ing_b"])
    await _add_patient_med(db, patient.id, "Synth A", cat1.id)
    await _add_patient_med(db, patient.id, "Synth B", cat2.id)

    db.add(
        MedicineSafetyRule(
            rule_code="SYNTH_INTERACT_A_B",
            rule_type=SafetyRuleType.DRUG_INTERACTION,
            ingredient_a="synth_ing_a",
            ingredient_b="synth_ing_b",
            severity=SafetySeverity.MODERATE,
            summary="Synthetic interaction test summary.",
            evidence_source="Synthetic Reference v1",
            source_url="https://example.org/reference",
            source_verified=True,
            review_status=ReviewStatus.SOURCE_CHECKED,
            rule_version="1.0",
            is_active=True,
        )
    )
    await db.flush()

    res = await MedicationSafetyEngine(db).evaluate_patient(patient.id)
    assert len(res.alerts) == 1
    assert res.alerts[0].rule_code == "SYNTH_INTERACT_A_B"
    assert res.alerts[0].category == "interaction"
    assert res.alerts[0].evidence.source_verified is True


async def test_combination_medicine_triggers_component_match(
    db: AsyncSession, patient: Patient
):
    await seed_medicine_catalog(db)
    combo = await _add_catalog_item(
        db, "SynthCombo", ["synth_ing_x", "synth_ing_y"]
    )
    single = await _add_catalog_item(db, "SynthSingleX", ["synth_ing_x"])
    await _add_patient_med(db, patient.id, "ComboBrand", combo.id)
    await _add_patient_med(db, patient.id, "SingleBrand", single.id)

    res = await MedicationSafetyEngine(db).evaluate_patient(patient.id)
    assert len(res.alerts) == 1
    assert res.alerts[0].rule_code == "DUPLICATE_ACTIVE_INGREDIENT"
    assert "synth_ing_x" in res.alerts[0].message


async def test_geriatric_criterion_requires_age_context(
    db: AsyncSession, patient: Patient
):
    await seed_medicine_catalog(db)
    cat = await _add_catalog_item(db, "SynthGeriatricMed", ["synth_ing_ger"])
    await _add_patient_med(db, patient.id, "Geriatric Med", cat.id)

    db.add(
        MedicineSafetyRule(
            rule_code="SYNTH_BEERS_65",
            rule_type=SafetyRuleType.GERIATRIC_BEERS,
            ingredient_a="synth_ing_ger",
            context_condition="age>=65",
            severity=SafetySeverity.REVIEW,
            summary="Synthetic geriatric criterion.",
            evidence_source="AGS Beers Criteria 2023 (Synthetic test)",
            source_url="https://pubmed.ncbi.nlm.nih.gov/37139824/",
            source_verified=True,
            review_status=ReviewStatus.SOURCE_CHECKED,
            rule_version="2023",
            is_active=True,
        )
    )
    await db.flush()

    # Without DOB (age unknown), age>=65 rule must NOT fire
    res_no_dob = await MedicationSafetyEngine(db).evaluate_patient(patient.id)
    assert res_no_dob.alerts == []

    # With age >= 65, rule triggers with clinician-review wording
    patient.date_of_birth = date.today() - timedelta(days=70 * 365)
    await db.flush()
    res_elderly = await MedicationSafetyEngine(db).evaluate_patient(patient.id)
    assert len(res_elderly.alerts) == 1
    assert res_elderly.alerts[0].category == "geriatric_pim"
    assert "Potentially inappropriate medication" in res_elderly.alerts[0].message


async def test_inactive_or_unreviewed_clinical_rule_does_not_fire(
    db: AsyncSession, patient: Patient
):
    await seed_medicine_catalog(db)
    cat1 = await _add_catalog_item(db, "SynthInactive1", ["synth_inact_1"])
    cat2 = await _add_catalog_item(db, "SynthInactive2", ["synth_inact_2"])
    await _add_patient_med(db, patient.id, "Med 1", cat1.id)
    await _add_patient_med(db, patient.id, "Med 2", cat2.id)

    # Inactive rule
    db.add(
        MedicineSafetyRule(
            rule_code="SYNTH_INACTIVE",
            rule_type=SafetyRuleType.DRUG_INTERACTION,
            ingredient_a="synth_inact_1",
            ingredient_b="synth_inact_2",
            severity=SafetySeverity.HIGH,
            summary="Should not fire when inactive.",
            evidence_source="Unverified",
            source_verified=True,
            review_status=ReviewStatus.SOURCE_CHECKED,
            is_active=False,
        )
    )
    # Active but unreviewed + unverified clinical rule
    db.add(
        MedicineSafetyRule(
            rule_code="SYNTH_UNREVIEWED",
            rule_type=SafetyRuleType.DRUG_INTERACTION,
            ingredient_a="synth_inact_1",
            ingredient_b="synth_inact_2",
            severity=SafetySeverity.HIGH,
            summary="Should not fire when unreviewed.",
            evidence_source="Unverified",
            source_verified=False,
            review_status=ReviewStatus.UNREVIEWED,
            is_active=True,
        )
    )
    await db.flush()

    res = await MedicationSafetyEngine(db).evaluate_patient(patient.id)
    assert res.alerts == []
