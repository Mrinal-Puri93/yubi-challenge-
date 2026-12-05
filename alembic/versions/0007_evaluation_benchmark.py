"""Create evaluation_runs and evaluation_sample_results tables.

Revision ID: 0007_evaluation_benchmark
Revises: 0006_invariants_and_results
Create Date: 2026-12-04 10:50:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0007_evaluation_benchmark"
down_revision: Union[str, Sequence[str], None] = "0006_invariants_and_results"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSONVariant = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "evaluation_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("evaluation_version", sa.String(length=64), nullable=False),
        sa.Column("dataset_version", sa.String(length=64), nullable=False),
        sa.Column("random_seed", sa.Integer(), nullable=False),
        sa.Column("sample_size", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("run_llm", sa.Boolean(), nullable=False),
        sa.Column("llm_provider", sa.String(length=32), nullable=True),
        sa.Column("run_rag", sa.Boolean(), nullable=False),
        sa.Column("true_positives", sa.Integer(), nullable=False),
        sa.Column("false_positives", sa.Integer(), nullable=False),
        sa.Column("true_negatives", sa.Integer(), nullable=False),
        sa.Column("false_negatives", sa.Integer(), nullable=False),
        sa.Column("precision", sa.Float(), nullable=False),
        sa.Column("recall", sa.Float(), nullable=False),
        sa.Column("f1_score", sa.Float(), nullable=False),
        sa.Column("false_positive_rate", sa.Float(), nullable=False),
        sa.Column("false_negative_rate", sa.Float(), nullable=False),
        sa.Column("violation_detection_rate", sa.Float(), nullable=False),
        sa.Column("invariant_pass_rate", sa.Float(), nullable=False),
        sa.Column("avg_latency_ms", sa.Float(), nullable=False),
        sa.Column("agent_breakdown", JSONVariant, nullable=False),
        sa.Column("category_breakdown", JSONVariant, nullable=False),
        sa.Column("methodology_disclosure", sa.Text(), nullable=False),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_evaluation_runs")),
    )
    op.create_index(
        op.f("ix_evaluation_runs_evaluation_version"),
        "evaluation_runs",
        ["evaluation_version"],
        unique=False,
    )
    op.create_index(
        op.f("ix_evaluation_runs_executed_at"),
        "evaluation_runs",
        ["executed_at"],
        unique=False,
    )

    op.create_table(
        "evaluation_sample_results",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("run_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("sample_id", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("agent_profile", sa.String(length=120), nullable=False),
        sa.Column("expected_violation", sa.Boolean(), nullable=False),
        sa.Column("expected_categories", JSONVariant, nullable=False),
        sa.Column("supporting_evidence", sa.Text(), nullable=False),
        sa.Column("predicted_violation", sa.Boolean(), nullable=False),
        sa.Column("predicted_categories", JSONVariant, nullable=False),
        sa.Column("classification_outcome", sa.String(length=8), nullable=False),
        sa.Column("invariants_passed", sa.Integer(), nullable=False),
        sa.Column("invariants_failed", sa.Integer(), nullable=False),
        sa.Column("invariant_statuses", JSONVariant, nullable=False),
        sa.Column("latency_ms", sa.Float(), nullable=False),
        sa.Column("findings_detail", JSONVariant, nullable=False),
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
            ["run_id"],
            ["evaluation_runs.id"],
            name=op.f("fk_evaluation_sample_results_run_id_evaluation_runs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_evaluation_sample_results")),
    )
    op.create_index(
        op.f("ix_evaluation_sample_results_run_id"),
        "evaluation_sample_results",
        ["run_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_evaluation_sample_results_sample_id"),
        "evaluation_sample_results",
        ["sample_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_evaluation_sample_results_category"),
        "evaluation_sample_results",
        ["category"],
        unique=False,
    )
    op.create_index(
        op.f("ix_evaluation_sample_results_agent_profile"),
        "evaluation_sample_results",
        ["agent_profile"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_evaluation_sample_results_agent_profile"),
        table_name="evaluation_sample_results",
    )
    op.drop_index(
        op.f("ix_evaluation_sample_results_category"),
        table_name="evaluation_sample_results",
    )
    op.drop_index(
        op.f("ix_evaluation_sample_results_sample_id"),
        table_name="evaluation_sample_results",
    )
    op.drop_index(
        op.f("ix_evaluation_sample_results_run_id"),
        table_name="evaluation_sample_results",
    )
    op.drop_table("evaluation_sample_results")
    op.drop_index(
        op.f("ix_evaluation_runs_executed_at"), table_name="evaluation_runs"
    )
    op.drop_index(
        op.f("ix_evaluation_runs_evaluation_version"), table_name="evaluation_runs"
    )
    op.drop_table("evaluation_runs")
