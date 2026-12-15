"""
CogniCompanion — Deterministic Medication Safety Engine
=======================================================
Orchestrates duplicate-ingredient, configured interaction, and geriatric
screening rules. Never uses an LLM to decide medication safety.
"""

from datetime import date, datetime, timezone
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domains.patients.models import Patient
from app.domains.timeline.models import (
    AlertStatus,
    Medication,
    MedicationAlert,
    MedicineCatalog,
    MedicineSafetyRule,
    SafetyRuleType,
)
from app.domains.timeline.rules.duplicate_rules import (
    EvaluatedAlert,
    MedIngredientProfile,
    evaluate_duplicate_ingredients,
)
from app.domains.timeline.rules.geriatric_rules import evaluate_geriatric_rules
from app.domains.timeline.rules.interaction_rules import evaluate_drug_interactions
from app.domains.timeline.schemas import (
    MedicationAlertItemResponse,
    MedicationSafetyResponse,
    SafetyEvidenceResponse,
)


def _compute_age_years(dob: date | None, today: date | None = None) -> int | None:
    if dob is None:
        return None
    ref = today or date.today()
    return ref.year - dob.year - ((ref.month, ref.day) < (dob.month, dob.day))


class MedicationSafetyEngine:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def evaluate_patient(self, patient_id: uuid.UUID) -> MedicationSafetyResponse:
        patient_res = await self._db.execute(
            select(Patient).where(Patient.id == patient_id)
        )
        patient = patient_res.scalar_one_or_none()
        age_years = _compute_age_years(patient.date_of_birth if patient else None)

        meds_res = await self._db.execute(
            select(Medication)
            .options(selectinload(Medication.catalog_entry))
            .where(Medication.patient_id == patient_id, Medication.is_active == True)  # noqa: E712
        )
        meds = list(meds_res.scalars().all())

        # Optional exact generic_name lookup for unlinked meds (never fuzzy brand matching)
        cat_by_name: dict[str, list[str]] = {}
        if any(m.catalog_entry is None for m in meds):
            cat_res = await self._db.execute(select(MedicineCatalog))
            for c in cat_res.scalars().all():
                cat_by_name[c.generic_name.strip().lower()] = list(c.normalized_ingredients)

        profiles: list[MedIngredientProfile] = []
        for m in meds:
            if m.catalog_entry is not None:
                ings = tuple(m.catalog_entry.normalized_ingredients or [])
            else:
                ings = tuple(cat_by_name.get(m.name.strip().lower(), []))
            profiles.append(
                MedIngredientProfile(
                    medication_id=m.id,
                    display_name=m.name,
                    normalized_ingredients=ings,
                )
            )

        rules_res = await self._db.execute(select(MedicineSafetyRule))
        all_rules = list(rules_res.scalars().all())

        dup_rule = next(
            (r for r in all_rules if r.rule_type == SafetyRuleType.DUPLICATE_INGREDIENT),
            None,
        )
        interaction_rules = [
            r for r in all_rules if r.rule_type == SafetyRuleType.DRUG_INTERACTION
        ]
        geriatric_rules = [
            r for r in all_rules if r.rule_type == SafetyRuleType.GERIATRIC_BEERS
        ]

        evaluated: list[EvaluatedAlert] = []
        evaluated.extend(evaluate_duplicate_ingredients(profiles, dup_rule))
        evaluated.extend(evaluate_drug_interactions(profiles, interaction_rules))
        evaluated.extend(evaluate_geriatric_rules(profiles, geriatric_rules, age_years))

        # Sync MedicationAlert rows in DB while preserving acknowledgements
        existing_res = await self._db.execute(
            select(MedicationAlert).where(
                MedicationAlert.patient_id == patient_id,
                MedicationAlert.status != AlertStatus.RESOLVED,
            )
        )
        existing_alerts = list(existing_res.scalars().all())
        existing_by_key: dict[tuple[str, tuple[str, ...]], MedicationAlert] = {
            (a.rule_code, tuple(sorted(a.affected_medication_ids))): a
            for a in existing_alerts
        }

        active_keys: set[tuple[str, tuple[str, ...]]] = set()
        response_items: list[MedicationAlertItemResponse] = []

        for ev in evaluated:
            med_id_strs = sorted(str(mid) for mid in ev.medicine_ids)
            key = (ev.rule_code, tuple(med_id_strs))
            active_keys.add(key)

            evidence_dict = {
                "source_title": ev.source_title,
                "source_url": ev.source_url,
                "rule_version": ev.rule_version,
                "source_verified": ev.source_verified,
                "review_status": ev.review_status.value,
                "action": ev.action,
            }

            stored = existing_by_key.get(key)
            if stored is None:
                stored = MedicationAlert(
                    patient_id=patient_id,
                    rule_id=ev.rule_id,
                    rule_code=ev.rule_code,
                    category=ev.category,
                    severity=ev.severity,
                    affected_medication_ids=med_id_strs,
                    message=ev.message,
                    evidence_snapshot=evidence_dict,
                    status=AlertStatus.OPEN,
                )
                self._db.add(stored)
                await self._db.flush()
            else:
                stored.message = ev.message
                stored.evidence_snapshot = evidence_dict

            response_items.append(
                MedicationAlertItemResponse(
                    id=stored.id,
                    rule_code=ev.rule_code,
                    category=ev.category,
                    severity=ev.severity,
                    message=ev.message,
                    medicine_ids=ev.medicine_ids,
                    evidence=SafetyEvidenceResponse(
                        source_title=ev.source_title,
                        source_url=ev.source_url,
                        rule_version=ev.rule_version,
                        source_verified=ev.source_verified,
                        review_status=ev.review_status,
                    ),
                    action=ev.action,
                    status=stored.status,
                    acknowledged_at=stored.acknowledged_at,
                )
            )

        # Resolve previously open alerts that no longer apply
        for key, old_alert in existing_by_key.items():
            if key not in active_keys and old_alert.status == AlertStatus.OPEN:
                old_alert.status = AlertStatus.RESOLVED

        await self._db.flush()

        return MedicationSafetyResponse(
            patient_id=patient_id,
            checked_at=datetime.now(timezone.utc),
            alerts=response_items,
        )
