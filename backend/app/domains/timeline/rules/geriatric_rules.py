"""
Geriatric Potentially Inappropriate Medication (PIM) Rule Handler
==================================================================
Evaluates active patient medications against sourced AGS Beers Criteria
rules with explicit age/condition context. Never labels a medicine as
universally unsafe.
"""

from app.domains.timeline.models import MedicineSafetyRule, ReviewStatus
from app.domains.timeline.rules.duplicate_rules import EvaluatedAlert, MedIngredientProfile


def evaluate_geriatric_rules(
    meds: list[MedIngredientProfile],
    rules: list[MedicineSafetyRule],
    patient_age_years: int | None,
) -> list[EvaluatedAlert]:
    """
    Evaluate sourced geriatric screening rules.
    Rules requiring age >= 65 only trigger when `patient_age_years` is known
    and meets the criterion threshold.
    """
    alerts: list[EvaluatedAlert] = []
    if not meds:
        return alerts

    for rule in rules:
        if not rule.is_active or not rule.source_verified:
            continue
        if rule.review_status == ReviewStatus.UNREVIEWED:
            continue
        if not rule.ingredient_a:
            continue

        ctx = (rule.context_condition or "").strip().lower()
        if "age>=65" in ctx or "age >= 65" in ctx:
            if patient_age_years is None or patient_age_years < 65:
                continue

        target_ing = rule.ingredient_a.strip().lower()
        for med in meds:
            ings = {i.strip().lower() for i in med.normalized_ingredients if i and i.strip()}
            if target_ing in ings:
                alerts.append(
                    EvaluatedAlert(
                        rule_id=rule.id,
                        rule_code=rule.rule_code,
                        category="geriatric_pim",
                        severity=rule.severity,
                        message=(
                            f"Potentially inappropriate medication — review with a qualified clinician: "
                            f"{med.display_name} ({target_ing}). {rule.summary}"
                        ),
                        medicine_ids=[med.medication_id],
                        source_title=rule.evidence_source,
                        source_url=rule.source_url,
                        rule_version=rule.rule_version,
                        source_verified=rule.source_verified,
                        review_status=rule.review_status,
                        action=rule.recommended_action,
                    )
                )

    return alerts
