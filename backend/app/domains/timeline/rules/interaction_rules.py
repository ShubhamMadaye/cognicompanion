"""
Ingredient-Pair Drug Interaction Rule Handler
==============================================
Evaluates active patient medications strictly against configured, active,
and source-verified interaction rules. Never infers interactions from
therapeutic class or model memory.
"""

from app.domains.timeline.models import MedicineSafetyRule, ReviewStatus
from app.domains.timeline.rules.duplicate_rules import EvaluatedAlert, MedIngredientProfile


def evaluate_drug_interactions(
    meds: list[MedIngredientProfile],
    rules: list[MedicineSafetyRule],
) -> list[EvaluatedAlert]:
    """
    Match configured ingredient-pair rules against normalized active ingredients
    across distinct patient medication records (including combination products).
    Only rules with `is_active=True`, `source_verified=True`, and
    `review_status != UNREVIEWED` are evaluated.
    """
    alerts: list[EvaluatedAlert] = []
    if len(meds) < 2:
        return alerts

    med_ingredients: list[tuple[MedIngredientProfile, set[str]]] = [
        (m, {i.strip().lower() for i in m.normalized_ingredients if i and i.strip()})
        for m in meds
    ]

    for rule in rules:
        if not rule.is_active or not rule.source_verified:
            continue
        if rule.review_status == ReviewStatus.UNREVIEWED:
            continue
        if not rule.ingredient_a or not rule.ingredient_b:
            continue

        ing_a = rule.ingredient_a.strip().lower()
        ing_b = rule.ingredient_b.strip().lower()

        meds_a = [m for m, ings in med_ingredients if ing_a in ings]
        meds_b = [m for m, ings in med_ingredients if ing_b in ings]

        if not meds_a or not meds_b:
            continue

        # Collect distinct medications involved in the pair
        for ma in meds_a:
            for mb in meds_b:
                if ma.medication_id == mb.medication_id:
                    continue
                pair_ids = sorted([ma.medication_id, mb.medication_id], key=str)
                alerts.append(
                    EvaluatedAlert(
                        rule_id=rule.id,
                        rule_code=rule.rule_code,
                        category="interaction",
                        severity=rule.severity,
                        message=(
                            f"Configured interaction check between {ma.display_name} ({ing_a}) "
                            f"and {mb.display_name} ({ing_b}): {rule.summary}"
                        ),
                        medicine_ids=pair_ids,
                        source_title=rule.evidence_source,
                        source_url=rule.source_url,
                        rule_version=rule.rule_version,
                        source_verified=rule.source_verified,
                        review_status=rule.review_status,
                        action=rule.recommended_action,
                    )
                )

    return alerts
