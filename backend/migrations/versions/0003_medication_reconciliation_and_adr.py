"""Add medication reconciliation fields, medication_audit_logs, and ADR severity/context

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-02
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE medication_type AS ENUM ('prescribed', 'otc', 'supplement');
        EXCEPTION WHEN duplicate_object THEN null; END $$;
        DO $$ BEGIN
            CREATE TYPE adverse_severity AS ENUM ('mild', 'moderate', 'severe');
        EXCEPTION WHEN duplicate_object THEN null; END $$;
    """)

    op.add_column(
        "medications",
        sa.Column(
            "medication_type",
            sa.String(30),
            nullable=False,
            server_default="prescribed",
        ),
    )
    op.add_column("medications", sa.Column("is_prn", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column("medications", sa.Column("paused_until", sa.Date(), nullable=True))

    op.add_column(
        "adverse_event_reports",
        sa.Column(
            "severity",
            postgresql.ENUM("mild", "moderate", "severe", name="adverse_severity", create_type=False),
            nullable=False,
            server_default="mild",
        ),
    )
    op.add_column("adverse_event_reports", sa.Column("recent_med_change", sa.Boolean(), nullable=False, server_default="false"))
    op.add_column("adverse_event_reports", sa.Column("context_note", sa.Text(), nullable=True))

    op.create_table(
        "medication_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor_role", sa.String(30), nullable=False),
        sa.Column("action", sa.String(60), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("before_snapshot", sa.JSON(), nullable=True),
        sa.Column("after_snapshot", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_medication_audit_logs_patient_id", "medication_audit_logs", ["patient_id"])


def downgrade() -> None:
    op.drop_table("medication_audit_logs")
    for col in ["context_note", "recent_med_change", "severity"]:
        op.drop_column("adverse_event_reports", col)
    for col in ["paused_until", "is_prn", "medication_type"]:
        op.drop_column("medications", col)
    op.execute("""
        DROP TYPE IF EXISTS adverse_severity;
        DROP TYPE IF EXISTS medication_type;
    """)
