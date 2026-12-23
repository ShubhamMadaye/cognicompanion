"""Add medicine_catalog, medicine_sources, medication_schedules, safety rules, alerts, and adverse events

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-02
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE review_status AS ENUM ('unreviewed', 'source_checked', 'professionally_reviewed');
        EXCEPTION WHEN duplicate_object THEN null; END $$;
        DO $$ BEGIN
            CREATE TYPE dose_event_type AS ENUM ('taken', 'snoozed', 'skipped', 'missed');
        EXCEPTION WHEN duplicate_object THEN null; END $$;
        DO $$ BEGIN
            CREATE TYPE safety_rule_type AS ENUM ('duplicate_ingredient', 'drug_interaction', 'geriatric_beers');
        EXCEPTION WHEN duplicate_object THEN null; END $$;
        DO $$ BEGIN
            CREATE TYPE safety_severity AS ENUM ('review', 'low', 'moderate', 'high');
        EXCEPTION WHEN duplicate_object THEN null; END $$;
        DO $$ BEGIN
            CREATE TYPE alert_status AS ENUM ('open', 'acknowledged', 'resolved');
        EXCEPTION WHEN duplicate_object THEN null; END $$;
        DO $$ BEGIN
            CREATE TYPE escalation_status AS ENUM ('recorded', 'caregiver_notified', 'clinician_review_requested', 'resolved');
        EXCEPTION WHEN duplicate_object THEN null; END $$;
    """)

    op.create_table(
        "medicine_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("source_code", sa.String(80), nullable=False, unique=True),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("publisher", sa.String(200), nullable=False),
        sa.Column("source_url", sa.String(500), nullable=True),
        sa.Column("publication_date", sa.String(50), nullable=True),
        sa.Column("last_checked_date", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_medicine_sources_source_code", "medicine_sources", ["source_code"])

    op.create_table(
        "medicine_catalog",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("generic_name", sa.String(200), nullable=False, unique=True),
        sa.Column("normalized_ingredients", sa.JSON(), nullable=False),
        sa.Column("brand_names", sa.JSON(), nullable=False),
        sa.Column("clinical_area", sa.String(120), nullable=False),
        sa.Column("therapeutic_class", sa.String(150), nullable=False),
        sa.Column("dosage_forms_strengths", sa.JSON(), nullable=True),
        sa.Column("general_info", sa.Text(), nullable=True),
        sa.Column("precautions", sa.Text(), nullable=True),
        sa.Column("has_safety_rule", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("medicine_sources.id", ondelete="SET NULL"), nullable=True),
        sa.Column("source_verified", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("review_status", postgresql.ENUM("unreviewed", "source_checked", "professionally_reviewed", name="review_status", create_type=False), nullable=False, server_default="unreviewed"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_medicine_catalog_generic_name", "medicine_catalog", ["generic_name"])
    op.create_index("ix_medicine_catalog_clinical_area", "medicine_catalog", ["clinical_area"])

    # Non-destructive extensions to medications
    op.add_column("medications", sa.Column("catalog_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("medicine_catalog.id", ondelete="SET NULL"), nullable=True))
    op.add_column("medications", sa.Column("dose_unit", sa.String(50), nullable=True))
    op.add_column("medications", sa.Column("prescribed_by", sa.String(200), nullable=True))
    op.add_column("medications", sa.Column("indication", sa.String(200), nullable=True))
    op.add_column("medications", sa.Column("instructions", sa.Text(), nullable=True))
    op.add_column("medications", sa.Column("entry_provenance", sa.String(50), nullable=False, server_default="user_entered"))
    op.add_column("medications", sa.Column("verification_status", sa.String(50), nullable=False, server_default="unverified"))
    op.create_index("ix_medications_catalog_id", "medications", ["catalog_id"])

    op.create_table(
        "medication_schedules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("medication_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("medications.id", ondelete="CASCADE"), nullable=False),
        sa.Column("scheduled_time", sa.Time(), nullable=False),
        sa.Column("dose_amount", sa.String(100), nullable=True),
        sa.Column("days_of_week", sa.Integer(), nullable=False, server_default="127"),
        sa.Column("timing_label", postgresql.ENUM("BEFORE_BREAKFAST", "AFTER_BREAKFAST", "BEFORE_LUNCH", "AFTER_LUNCH", "BEFORE_DINNER", "AFTER_DINNER", "BEDTIME", "SPECIFIC_TIME", name="medication_timing", create_type=False), nullable=False, server_default="SPECIFIC_TIME"),
        sa.Column("timezone_name", sa.String(64), nullable=False, server_default="UTC"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_medication_schedules_medication_id", "medication_schedules", ["medication_id"])

    # Non-destructive extensions to medication_adherence_logs
    op.add_column("medication_adherence_logs", sa.Column("schedule_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("medication_schedules.id", ondelete="SET NULL"), nullable=True))
    op.add_column("medication_adherence_logs", sa.Column("client_event_id", postgresql.UUID(as_uuid=True), nullable=True, unique=True))
    op.add_column("medication_adherence_logs", sa.Column("dose_occurrence_key", sa.String(140), nullable=True))
    op.add_column("medication_adherence_logs", sa.Column("event_type", postgresql.ENUM("taken", "snoozed", "skipped", "missed", name="dose_event_type", create_type=False), nullable=False, server_default="taken"))
    op.add_column("medication_adherence_logs", sa.Column("scheduled_timestamp", sa.DateTime(timezone=True), nullable=True))
    op.add_column("medication_adherence_logs", sa.Column("event_timestamp", sa.DateTime(timezone=True), nullable=True))
    op.add_column("medication_adherence_logs", sa.Column("skip_reason", sa.String(300), nullable=True))
    op.add_column("medication_adherence_logs", sa.Column("event_source", sa.String(50), nullable=True))
    op.create_index("ix_medication_adherence_logs_schedule_id", "medication_adherence_logs", ["schedule_id"])
    op.create_index("ix_medication_adherence_logs_client_event_id", "medication_adherence_logs", ["client_event_id"])
    op.create_index("ix_medication_adherence_logs_dose_occurrence_key", "medication_adherence_logs", ["dose_occurrence_key"])

    op.create_table(
        "medicine_safety_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("rule_code", sa.String(100), nullable=False, unique=True),
        sa.Column("rule_type", postgresql.ENUM("duplicate_ingredient", "drug_interaction", "geriatric_beers", name="safety_rule_type", create_type=False), nullable=False),
        sa.Column("ingredient_a", sa.String(150), nullable=True),
        sa.Column("ingredient_b", sa.String(150), nullable=True),
        sa.Column("context_condition", sa.String(200), nullable=True),
        sa.Column("severity", postgresql.ENUM("review", "low", "moderate", "high", name="safety_severity", create_type=False), nullable=False, server_default="review"),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("recommended_action", sa.Text(), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("medicine_sources.id", ondelete="SET NULL"), nullable=True),
        sa.Column("evidence_source", sa.String(300), nullable=False),
        sa.Column("source_url", sa.String(500), nullable=True),
        sa.Column("source_verified", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("review_status", postgresql.ENUM("unreviewed", "source_checked", "professionally_reviewed", name="review_status", create_type=False), nullable=False, server_default="unreviewed"),
        sa.Column("rule_version", sa.String(30), nullable=False, server_default="1.0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_medicine_safety_rules_rule_code", "medicine_safety_rules", ["rule_code"])
    op.create_index("ix_medicine_safety_rules_rule_type", "medicine_safety_rules", ["rule_type"])

    op.create_table(
        "medication_alerts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rule_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("medicine_safety_rules.id", ondelete="SET NULL"), nullable=True),
        sa.Column("rule_code", sa.String(100), nullable=False),
        sa.Column("category", sa.String(60), nullable=False),
        sa.Column("severity", postgresql.ENUM("review", "low", "moderate", "high", name="safety_severity", create_type=False), nullable=False, server_default="review"),
        sa.Column("affected_medication_ids", sa.JSON(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("evidence_snapshot", sa.JSON(), nullable=False),
        sa.Column("status", postgresql.ENUM("open", "acknowledged", "resolved", name="alert_status", create_type=False), nullable=False, server_default="open"),
        sa.Column("acknowledged_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_medication_alerts_patient_id", "medication_alerts", ["patient_id"])

    op.create_table(
        "adverse_event_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False),
        sa.Column("medication_ids", sa.JSON(), nullable=False),
        sa.Column("symptoms", sa.Text(), nullable=False),
        sa.Column("onset_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("reporter_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reporter_role", sa.String(30), nullable=False),
        sa.Column("escalation_status", postgresql.ENUM("recorded", "caregiver_notified", "clinician_review_requested", "resolved", name="escalation_status", create_type=False), nullable=False, server_default="recorded"),
    )
    op.create_index("ix_adverse_event_reports_patient_id", "adverse_event_reports", ["patient_id"])


def downgrade() -> None:
    op.drop_table("adverse_event_reports")
    op.drop_table("medication_alerts")
    op.drop_table("medicine_safety_rules")

    op.drop_index("ix_medication_adherence_logs_dose_occurrence_key", table_name="medication_adherence_logs")
    op.drop_index("ix_medication_adherence_logs_client_event_id", table_name="medication_adherence_logs")
    op.drop_index("ix_medication_adherence_logs_schedule_id", table_name="medication_adherence_logs")
    for col in ["event_source", "skip_reason", "event_timestamp", "scheduled_timestamp", "event_type", "dose_occurrence_key", "client_event_id", "schedule_id"]:
        op.drop_column("medication_adherence_logs", col)

    op.drop_table("medication_schedules")

    op.drop_index("ix_medications_catalog_id", table_name="medications")
    for col in ["verification_status", "entry_provenance", "instructions", "indication", "prescribed_by", "dose_unit", "catalog_id"]:
        op.drop_column("medications", col)

    op.drop_table("medicine_catalog")
    op.drop_table("medicine_sources")

    op.execute("""
        DROP TYPE IF EXISTS escalation_status;
        DROP TYPE IF EXISTS alert_status;
        DROP TYPE IF EXISTS safety_severity;
        DROP TYPE IF EXISTS safety_rule_type;
        DROP TYPE IF EXISTS dose_event_type;
        DROP TYPE IF EXISTS review_status;
    """)
