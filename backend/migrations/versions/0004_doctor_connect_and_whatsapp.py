"""Add doctor_profiles, doctor_patient_connections, consent_records, appointments, consultation_records, and whatsapp_notification_logs

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-04
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE doctor_verification_status AS ENUM ('PENDING', 'UNDER_REVIEW', 'VERIFIED', 'REJECTED', 'SUSPENDED');
        EXCEPTION WHEN duplicate_object THEN null; END $$;
        DO $$ BEGIN
            CREATE TYPE connection_status AS ENUM ('invited', 'pending', 'active', 'rejected', 'revoked');
        EXCEPTION WHEN duplicate_object THEN null; END $$;
        DO $$ BEGIN
            CREATE TYPE consent_scope AS ENUM ('medications', 'adherence', 'adverse_events', 'appointments', 'notifications');
        EXCEPTION WHEN duplicate_object THEN null; END $$;
        DO $$ BEGIN
            CREATE TYPE appointment_status AS ENUM ('requested', 'confirmed', 'rescheduled', 'completed', 'cancelled');
        EXCEPTION WHEN duplicate_object THEN null; END $$;
    """)

    op.create_table(
        "doctor_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("full_name", sa.String(200), nullable=False),
        sa.Column("qualifications", sa.String(200), nullable=True),
        sa.Column("speciality", sa.String(120), nullable=False),
        sa.Column("registration_number", sa.String(100), nullable=True),
        sa.Column("clinic_name", sa.String(200), nullable=True),
        sa.Column("city", sa.String(120), nullable=True),
        sa.Column("locality", sa.String(120), nullable=True),
        sa.Column("languages", sa.JSON(), nullable=False),
        sa.Column("consultation_modes", sa.JSON(), nullable=False),
        sa.Column("availability_note", sa.String(300), nullable=True),
        sa.Column("verification_status", postgresql.ENUM("PENDING", "UNDER_REVIEW", "VERIFIED", "REJECTED", "SUSPENDED", name="doctor_verification_status", create_type=False), nullable=False, server_default="PENDING"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_doctor_profiles_speciality", "doctor_profiles", ["speciality"])
    op.create_index("ix_doctor_profiles_city", "doctor_profiles", ["city"])

    op.create_table(
        "doctor_patient_connections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False),
        sa.Column("doctor_profile_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("doctor_profiles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("invited_doctor_name", sa.String(200), nullable=True),
        sa.Column("invited_doctor_phone", sa.String(30), nullable=True),
        sa.Column("invited_doctor_email", sa.String(255), nullable=True),
        sa.Column("status", postgresql.ENUM("invited", "pending", "active", "rejected", "revoked", name="connection_status", create_type=False), nullable=False, server_default="pending"),
        sa.Column("initiated_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_doctor_patient_connections_patient_id", "doctor_patient_connections", ["patient_id"])

    op.create_table(
        "consent_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recipient_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recipient_type", sa.String(30), nullable=False),
        sa.Column("scope", postgresql.ENUM("medications", "adherence", "adverse_events", "appointments", "notifications", name="consent_scope", create_type=False), nullable=False),
        sa.Column("purpose", sa.String(250), nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consent_version", sa.String(20), nullable=False, server_default="1.0"),
        sa.Column("consent_method", sa.String(40), nullable=False, server_default="in_app"),
    )
    op.create_index("ix_consent_records_patient_id", "consent_records", ["patient_id"])

    op.create_table(
        "appointments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False),
        sa.Column("doctor_profile_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("doctor_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("requested_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("requested_datetime", sa.DateTime(timezone=True), nullable=False),
        sa.Column("confirmed_datetime", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consultation_mode", sa.String(40), nullable=False, server_default="in_person"),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("status", postgresql.ENUM("requested", "confirmed", "rescheduled", "completed", "cancelled", name="appointment_status", create_type=False), nullable=False, server_default="requested"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_appointments_patient_id", "appointments", ["patient_id"])

    op.create_table(
        "consultation_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("appointment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("patients.id", ondelete="CASCADE"), nullable=False),
        sa.Column("doctor_profile_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("doctor_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("follow_up_instructions", sa.Text(), nullable=True),
        sa.Column("follow_up_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_consultation_records_patient_id", "consultation_records", ["patient_id"])

    op.create_table(
        "whatsapp_notification_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("patients.id", ondelete="CASCADE"), nullable=True),
        sa.Column("recipient_phone", sa.String(30), nullable=False),
        sa.Column("recipient_role", sa.String(30), nullable=False),
        sa.Column("event_type", sa.String(60), nullable=False),
        sa.Column("command_or_template", sa.String(80), nullable=True),
        sa.Column("message_body", sa.Text(), nullable=False),
        sa.Column("delivery_status", sa.String(30), nullable=False, server_default="dry_run"),
        sa.Column("provider_message_id", sa.String(120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_whatsapp_notification_logs_patient_id", "whatsapp_notification_logs", ["patient_id"])


def downgrade() -> None:
    op.drop_table("whatsapp_notification_logs")
    op.drop_table("consultation_records")
    op.drop_table("appointments")
    op.drop_table("consent_records")
    op.drop_table("doctor_patient_connections")
    op.drop_table("doctor_profiles")
    op.execute("""
        DROP TYPE IF EXISTS appointment_status;
        DROP TYPE IF EXISTS consent_scope;
        DROP TYPE IF EXISTS connection_status;
        DROP TYPE IF EXISTS doctor_verification_status;
    """)
