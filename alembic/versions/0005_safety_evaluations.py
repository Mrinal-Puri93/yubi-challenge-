"""Create safety_evaluations and safety_violations tables.

Revision ID: 0005_safety_evaluations
Revises: 0004_policies_and_rag
Create Date: 2026-12-04 10:35:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0005_safety_evaluations"
down_revision: Union[str, Sequence[str], None] = "0004_policies_and_rag"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSONVariant = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "safety_evaluations",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("call_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("agent_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("overall_risk", sa.String(length=24), nullable=False),
        sa.Column("safety_score", sa.Float(), nullable=False),
        sa.Column("layer1_count", sa.Integer(), nullable=False),
        sa.Column("layer2_status", sa.String(length=40), nullable=False),
        sa.Column("layer2_provider", sa.String(length=32), nullable=True),
        sa.Column("layer2_model", sa.String(length=120), nullable=True),
        sa.Column("layer2_count", sa.Integer(), nullable=False),
        sa.Column("layer2_error", sa.Text(), nullable=True),
        sa.Column("layer3_status", sa.String(length=48), nullable=False),
        sa.Column("retrieved_policies_count", sa.Integer(), nullable=False),
        sa.Column("retrieved_policies", JSONVariant, nullable=False),
        sa.Column("disclaimer", sa.Text(), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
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
            ["agent_id"],
            ["agents.id"],
            name=op.f("fk_safety_evaluations_agent_id_agents"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["call_id"],
            ["calls.id"],
            name=op.f("fk_safety_evaluations_call_id_calls"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_safety_evaluations")),
    )
    op.create_index(
        op.f("ix_safety_evaluations_call_id"),
        "safety_evaluations",
        ["call_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_safety_evaluations_agent_id"),
        "safety_evaluations",
        ["agent_id"],
        unique=False,
    )

    op.create_table(
        "safety_violations",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("evaluation_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("call_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("agent_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("violation_category", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("detection_layer", sa.String(length=32), nullable=False),
        sa.Column("finding_nature", sa.String(length=24), nullable=False),
        sa.Column("transcript_evidence", sa.Text(), nullable=False),
        sa.Column("policy_reference", sa.Text(), nullable=True),
        sa.Column("policy_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("corrective_action", sa.Text(), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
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
            ["agent_id"],
            ["agents.id"],
            name=op.f("fk_safety_violations_agent_id_agents"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["call_id"],
            ["calls.id"],
            name=op.f("fk_safety_violations_call_id_calls"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["evaluation_id"],
            ["safety_evaluations.id"],
            name=op.f("fk_safety_violations_evaluation_id_safety_evaluations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_safety_violations")),
    )
    op.create_index(
        op.f("ix_safety_violations_evaluation_id"),
        "safety_violations",
        ["evaluation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_safety_violations_call_id"),
        "safety_violations",
        ["call_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_safety_violations_agent_id"),
        "safety_violations",
        ["agent_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_safety_violations_violation_category"),
        "safety_violations",
        ["violation_category"],
        unique=False,
    )
    op.create_index(
        op.f("ix_safety_violations_severity"),
        "safety_violations",
        ["severity"],
        unique=False,
    )
    op.create_index(
        op.f("ix_safety_violations_detection_layer"),
        "safety_violations",
        ["detection_layer"],
        unique=False,
    )
    op.create_index(
        op.f("ix_safety_violations_finding_nature"),
        "safety_violations",
        ["finding_nature"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_safety_violations_finding_nature"), table_name="safety_violations")
    op.drop_index(op.f("ix_safety_violations_detection_layer"), table_name="safety_violations")
    op.drop_index(op.f("ix_safety_violations_severity"), table_name="safety_violations")
    op.drop_index(op.f("ix_safety_violations_violation_category"), table_name="safety_violations")
    op.drop_index(op.f("ix_safety_violations_agent_id"), table_name="safety_violations")
    op.drop_index(op.f("ix_safety_violations_call_id"), table_name="safety_violations")
    op.drop_index(op.f("ix_safety_violations_evaluation_id"), table_name="safety_violations")
    op.drop_table("safety_violations")
    op.drop_index(op.f("ix_safety_evaluations_agent_id"), table_name="safety_evaluations")
    op.drop_index(op.f("ix_safety_evaluations_call_id"), table_name="safety_evaluations")
    op.drop_table("safety_evaluations")
