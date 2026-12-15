"""Add medication_type, is_prn, ADR severity/recent_med_change, and medication_audit_logs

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
    op.add_column("medications", sa.Column("medication_type", sa.String(30), nullable=False, server_default="prescribed"))
    op.add_column("medications", sa.Column("is_prn", sa.Boolean(), nullable=False, server_default="false"))

    op.add_column("adverse_event_reports", sa.Column("severity", sa.String(20), nullable=False, server_default="mild"))
    op.add_column("adverse_event_reports", sa.Column("recent_med_change", sa.Boolean(), nullable=False, server_default="false"))

    op.create_table(
        "medication_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor_role", sa.String(30), nullable=False, server_default="SYSTEM"),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("medication_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("medication_name", sa.String(200), nullable=False),
        sa.Column("changes", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_medication_audit_logs_patient_id", "medication_audit_logs", ["patient_id"])
    op.create_index("ix_medication_audit_logs_action", "medication_audit_logs", ["action"])


def downgrade() -> None:
    op.drop_table("medication_audit_logs")
    op.drop_column("adverse_event_reports", "recent_med_change")
    op.drop_column("adverse_event_reports", "severity")
    op.drop_column("medications", "is_prn")
    op.drop_column("medications", "medication_type")
