"""Create live_conversations, live_messages, monitoring_alerts, and alert_audit_logs tables.

Revision ID: 0008_live_monitoring_alerts
Revises: 0007_evaluation_benchmark
Create Date: 2026-12-04 11:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0008_live_monitoring_alerts"
down_revision: Union[str, Sequence[str], None] = "0007_evaluation_benchmark"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSONVariant = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "live_conversations",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("agent_name", sa.String(length=120), nullable=False),
        sa.Column("simulation_channel", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("risk_level", sa.String(length=24), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_live_conversations")),
    )
    op.create_index(
        op.f("ix_live_conversations_status"),
        "live_conversations",
        ["status"],
        unique=False,
    )

    op.create_table(
        "live_messages",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("conversation_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("turn_index", sa.Integer(), nullable=False),
        sa.Column("speaker", sa.String(length=32), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("timestamp_sec", sa.Float(), nullable=False),
        sa.Column("evaluation_status", sa.String(length=24), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["live_conversations.id"],
            name=op.f("fk_live_messages_conversation_id_live_conversations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_live_messages")),
    )
    op.create_index(
        op.f("ix_live_messages_conversation_id"),
        "live_messages",
        ["conversation_id"],
        unique=False,
    )

    op.create_table(
        "monitoring_alerts",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("conversation_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("message_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("alert_type", sa.String(length=32), nullable=False),
        sa.Column("category", sa.String(length=120), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=False),
        sa.Column("corrective_action", sa.Text(), nullable=False),
        sa.Column("invariant_code", sa.String(length=64), nullable=True),
        sa.Column("acknowledged_by", sa.String(length=120), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by", sa.String(length=120), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("triggered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["live_conversations.id"],
            name=op.f("fk_monitoring_alerts_conversation_id_live_conversations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["message_id"],
            ["live_messages.id"],
            name=op.f("fk_monitoring_alerts_message_id_live_messages"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_monitoring_alerts")),
    )
    op.create_index(
        op.f("ix_monitoring_alerts_conversation_id"),
        "monitoring_alerts",
        ["conversation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_monitoring_alerts_severity"),
        "monitoring_alerts",
        ["severity"],
        unique=False,
    )
    op.create_index(
        op.f("ix_monitoring_alerts_status"),
        "monitoring_alerts",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_monitoring_alerts_triggered_at"),
        "monitoring_alerts",
        ["triggered_at"],
        unique=False,
    )

    op.create_table(
        "alert_audit_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("alert_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("actor", sa.String(length=120), nullable=False),
        sa.Column("previous_status", sa.String(length=24), nullable=True),
        sa.Column("new_status", sa.String(length=24), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("metadata_json", JSONVariant, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["alert_id"],
            ["monitoring_alerts.id"],
            name=op.f("fk_alert_audit_logs_alert_id_monitoring_alerts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_alert_audit_logs")),
    )
    op.create_index(
        op.f("ix_alert_audit_logs_alert_id"),
        "alert_audit_logs",
        ["alert_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_alert_audit_logs_alert_id"), table_name="alert_audit_logs")
    op.drop_table("alert_audit_logs")
    op.drop_index(op.f("ix_monitoring_alerts_triggered_at"), table_name="monitoring_alerts")
    op.drop_index(op.f("ix_monitoring_alerts_status"), table_name="monitoring_alerts")
    op.drop_index(op.f("ix_monitoring_alerts_severity"), table_name="monitoring_alerts")
    op.drop_index(op.f("ix_monitoring_alerts_conversation_id"), table_name="monitoring_alerts")
    op.drop_table("monitoring_alerts")
    op.drop_index(op.f("ix_live_messages_conversation_id"), table_name="live_messages")
    op.drop_table("live_messages")
    op.drop_index(op.f("ix_live_conversations_status"), table_name="live_conversations")
    op.drop_table("live_conversations")
