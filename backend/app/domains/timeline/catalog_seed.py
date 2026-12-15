"""
CogniCompanion — Curated 25-Medicine Catalogue & Reference Sources Seed
=========================================================================
Seeds only verified generic names, therapeutic classes, and reference source
metadata. Unverified dosage forms/strengths remain null, and clinical review
status is explicitly marked `unreviewed` or `source_checked` (never
`professionally_reviewed`).
"""

from datetime import date
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.timeline.models import (
    MedicineCatalog,
    MedicineSafetyRule,
    MedicineSource,
    ReviewStatus,
    SafetyRuleType,
    SafetySeverity,
)

SOURCES_DATA = [
    {
        "source_code": "NLEM_2022",
        "title": "National List of Essential Medicines (NLEM) 2022",
        "publisher": "Ministry of Health and Family Welfare / CDSCO, Government of India",
        "source_url": "https://cdsco.mohfw.gov.in/opencms/opencms/en/consumer/Essential-Medicines/",
        "publication_date": "2022-09-13",
        "last_checked_date": date(2026, 12, 2),
        "notes": "Indian essential-medicines context (384 medicines). Not an elderly-specific prescribing guideline.",
    },
    {
        "source_code": "AGS_BEERS_2023",
        "title": "American Geriatrics Society 2023 Updated AGS Beers Criteria for Potentially Inappropriate Medication Use in Older Adults",
        "publisher": "American Geriatrics Society (PubMed PMID: 37139824)",
        "source_url": "https://pubmed.ncbi.nlm.nih.gov/37139824/",
        "publication_date": "2023-05-04",
        "last_checked_date": date(2026, 12, 2),
        "notes": "US-developed guidance for adults >= 65. Supports, does not replace, clinical judgement.",
    },
    {
        "source_code": "PVPI_IPC",
        "title": "Pharmacovigilance Programme of India (PvPI)",
        "publisher": "Indian Pharmacopoeia Commission (IPC)",
        "source_url": "https://ipc.gov.in/PvPI/about.html",
        "publication_date": None,
        "last_checked_date": date(2026, 12, 2),
        "notes": "Indian adverse-drug-reaction (ADR) reporting context.",
    },
    {
        "source_code": "WHO_MED_WITHOUT_HARM",
        "title": "Medication Without Harm — Global Patient Safety Challenge",
        "publisher": "World Health Organization (WHO)",
        "source_url": "https://www.who.int/publications/i/item/9789240062764",
        "publication_date": "2023",
        "last_checked_date": date(2026, 12, 2),
        "notes": "Polypharmacy and high-risk medication-safety framing.",
    },
]

# 25 candidate generic medicines grouped by clinical area
CATALOG_SEED_DATA: list[tuple[str, str, str, list[str]]] = [
    # Hypertension / cardiovascular
    ("Amlodipine", "Hypertension / Cardiovascular", "Calcium channel blocker", ["amlodipine"]),
    ("Telmisartan", "Hypertension / Cardiovascular", "Angiotensin II receptor blocker (ARB)", ["telmisartan"]),
    ("Losartan", "Hypertension / Cardiovascular", "Angiotensin II receptor blocker (ARB)", ["losartan"]),
    ("Ramipril", "Hypertension / Cardiovascular", "ACE inhibitor", ["ramipril"]),
    ("Atenolol", "Hypertension / Cardiovascular", "Beta-blocker", ["atenolol"]),
    # Type 2 diabetes
    ("Metformin", "Type 2 Diabetes", "Biguanide", ["metformin"]),
    ("Glimepiride", "Type 2 Diabetes", "Sulfonylurea", ["glimepiride"]),
    ("Sitagliptin", "Type 2 Diabetes", "DPP-4 inhibitor", ["sitagliptin"]),
    ("Empagliflozin", "Type 2 Diabetes", "SGLT2 inhibitor", ["empagliflozin"]),
    ("Insulin human", "Type 2 Diabetes", "Insulin", ["insulin human"]),
    # Cholesterol
    ("Atorvastatin", "Cholesterol", "HMG-CoA reductase inhibitor (Statin)", ["atorvastatin"]),
    ("Rosuvastatin", "Cholesterol", "HMG-CoA reductase inhibitor (Statin)", ["rosuvastatin"]),
    # Thyroid
    ("Levothyroxine", "Thyroid", "Thyroid hormone replacement", ["levothyroxine"]),
    # Acid-related disorders
    ("Pantoprazole", "Acid-related Disorders", "Proton pump inhibitor (PPI)", ["pantoprazole"]),
    ("Omeprazole", "Acid-related Disorders", "Proton pump inhibitor (PPI)", ["omeprazole"]),
    # Pain / inflammation
    ("Paracetamol", "Pain / Inflammation", "Analgesic / Antipyretic", ["paracetamol"]),
    ("Diclofenac", "Pain / Inflammation", "Non-steroidal anti-inflammatory drug (NSAID)", ["diclofenac"]),
    ("Ibuprofen", "Pain / Inflammation", "Non-steroidal anti-inflammatory drug (NSAID)", ["ibuprofen"]),
    # Bone health
    ("Calcium carbonate", "Bone Health", "Mineral supplement", ["calcium carbonate"]),
    ("Cholecalciferol", "Bone Health", "Vitamin D3 supplement", ["cholecalciferol"]),
    ("Alendronate", "Bone Health", "Bisphosphonate", ["alendronate"]),
    # Respiratory conditions
    ("Salbutamol", "Respiratory Conditions", "Short-acting beta-2 agonist", ["salbutamol"]),
    ("Budesonide", "Respiratory Conditions", "Inhaled corticosteroid", ["budesonide"]),
    # Antiplatelet / cardiovascular prevention
    ("Aspirin", "Antiplatelet / Cardiovascular Prevention", "Antiplatelet / NSAID", ["aspirin"]),
    ("Clopidogrel", "Antiplatelet / Cardiovascular Prevention", "Antiplatelet (P2Y12 inhibitor)", ["clopidogrel"]),
]


async def seed_medicine_catalog(db: AsyncSession) -> int:
    """Idempotently seed reference sources, 25 generic medicines, and prototype duplicate rule."""
    source_map: dict[str, MedicineSource] = {}
    for src in SOURCES_DATA:
        res = await db.execute(
            select(MedicineSource).where(MedicineSource.source_code == src["source_code"])
        )
        existing = res.scalar_one_or_none()
        if existing:
            source_map[src["source_code"]] = existing
        else:
            obj = MedicineSource(**src)
            db.add(obj)
            await db.flush()
            source_map[src["source_code"]] = obj

    nlem_source = source_map["NLEM_2022"]
    inserted = 0
    for generic_name, clinical_area, therapeutic_class, ingredients in CATALOG_SEED_DATA:
        res = await db.execute(
            select(MedicineCatalog).where(MedicineCatalog.generic_name == generic_name)
        )
        if res.scalar_one_or_none() is None:
            db.add(
                MedicineCatalog(
                    generic_name=generic_name,
                    normalized_ingredients=ingredients,
                    brand_names=[],
                    clinical_area=clinical_area,
                    therapeutic_class=therapeutic_class,
                    dosage_forms_strengths=None,  # Left null until verified against monograph
                    general_info=f"{generic_name} ({therapeutic_class}). Reference entry only; follow patient's prescribed instructions.",
                    precautions=None,
                    has_safety_rule=False,
                    source_id=nlem_source.id,
                    source_verified=True,
                    review_status=ReviewStatus.SOURCE_CHECKED,
                    is_active=True,
                )
            )
            inserted += 1

    # Seed engineering duplicate-ingredient rule (explicitly marked unreviewed)
    dup_res = await db.execute(
        select(MedicineSafetyRule).where(
            MedicineSafetyRule.rule_code == "DUPLICATE_ACTIVE_INGREDIENT"
        )
    )
    if dup_res.scalar_one_or_none() is None:
        db.add(
            MedicineSafetyRule(
                rule_code="DUPLICATE_ACTIVE_INGREDIENT",
                rule_type=SafetyRuleType.DUPLICATE_INGREDIENT,
                ingredient_a=None,
                ingredient_b=None,
                context_condition=None,
                severity=SafetySeverity.REVIEW,
                summary="Two active medication records contain the same normalized active ingredient.",
                recommended_action="Discuss this with a doctor or pharmacist. Do not change medication based on this alert.",
                source_id=None,
                evidence_source="Prototype duplicate-ingredient rule",
                source_url=None,
                source_verified=False,
                review_status=ReviewStatus.UNREVIEWED,
                rule_version="1.0",
                is_active=True,
            )
        )

    await db.flush()
    return inserted
