"""
Duplicate Active-Ingredient Rule Handler
=========================================
Detects duplicate normalized active ingredients across a patient's active
medications (including combination products), never matching by brand-name
similarity or therapeutic class alone.
"""

from collections import defaultdict
from dataclasses import dataclass
import uuid

from app.domains.timeline.models import MedicineSafetyRule, ReviewStatus, SafetySeverity


@dataclass(frozen=True)
class MedIngredientProfile:
    medication_id: uuid.UUID
    display_name: str
    normalized_ingredients: tuple[str, ...]


@dataclass(frozen=True)
class EvaluatedAlert:
    rule_id: uuid.UUID | None
    rule_code: str
    category: str
    severity: SafetySeverity
    message: str
    medicine_ids: list[uuid.UUID]
    source_title: str
    source_url: str | None
    rule_version: str
    source_verified: bool
    review_status: ReviewStatus
    action: str


def evaluate_duplicate_ingredients(
    meds: list[MedIngredientProfile],
    configured_rule: MedicineSafetyRule | None = None,
) -> list[EvaluatedAlert]:
    """
    Flag when two or more active medication records share at least one
    normalized active ingredient. Supports combination medicines by indexing
    each individual normalized ingredient separately.
    """
    if configured_rule is not None and not configured_rule.is_active:
        return []

    by_ingredient: dict[str, list[MedIngredientProfile]] = defaultdict(list)
    for med in meds:
        # Deduplicate within a single medication record, then index per ingredient
        for ing in set(i.strip().lower() for i in med.normalized_ingredients if i and i.strip()):
            by_ingredient[ing].append(med)

    alerts: list[EvaluatedAlert] = []
    seen_pairs: set[tuple[str, tuple[uuid.UUID, ...]]] = set()

    for ing, matching_meds in sorted(by_ingredient.items()):
        if len(matching_meds) < 2:
            continue
        med_ids = tuple(sorted((m.medication_id for m in matching_meds), key=str))
        key = (ing, med_ids)
        if key in seen_pairs:
            continue
        seen_pairs.add(key)

        names = ", ".join(m.display_name for m in matching_meds)
        alerts.append(
            EvaluatedAlert(
                rule_id=configured_rule.id if configured_rule else None,
                rule_code=configured_rule.rule_code if configured_rule else "DUPLICATE_ACTIVE_INGREDIENT",
                category="duplicate",
                severity=configured_rule.severity if configured_rule else SafetySeverity.REVIEW,
                message=(
                    f"Possible duplicate active ingredient ('{ing}') across recorded medicines: {names}."
                ),
                medicine_ids=list(med_ids),
                source_title=(
                    configured_rule.evidence_source
                    if configured_rule
                    else "Prototype duplicate-ingredient rule"
                ),
                source_url=configured_rule.source_url if configured_rule else None,
                rule_version=configured_rule.rule_version if configured_rule else "1.0",
                source_verified=configured_rule.source_verified if configured_rule else False,
                review_status=(
                    configured_rule.review_status
                    if configured_rule
                    else ReviewStatus.UNREVIEWED
                ),
                action=(
                    configured_rule.recommended_action
                    if configured_rule
                    else "Discuss this with a doctor or pharmacist. Do not change medication based on this alert."
                ),
            )
        )

    return alerts
