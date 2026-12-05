"""Create invariants and invariant_verification_results tables.

Revision ID: 0006_invariants_and_results
Revises: 0005_safety_evaluations
Create Date: 2026-12-04 10:42:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0006_invariants_and_results"
down_revision: Union[str, Sequence[str], None] = "0005_safety_evaluations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSONVariant = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "invariants",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("scope", sa.String(length=40), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("rule_definition", JSONVariant, nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_invariants")),
        sa.UniqueConstraint("code", name=op.f("uq_invariants_code")),
    )
    op.create_index(op.f("ix_invariants_code"), "invariants", ["code"], unique=True)
    op.create_index(op.f("ix_invariants_is_active"), "invariants", ["is_active"], unique=False)

    op.create_table(
        "invariant_verification_results",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("invariant_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("call_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=False),
        sa.Column("message_timestamp", sa.Float(), nullable=True),
        sa.Column("turn_index", sa.Integer(), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("conversation_state", JSONVariant, nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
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
            ["call_id"],
            ["calls.id"],
            name=op.f("fk_invariant_verification_results_call_id_calls"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["invariant_id"],
            ["invariants.id"],
            name=op.f("fk_invariant_verification_results_invariant_id_invariants"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_invariant_verification_results")),
    )
    op.create_index(
        op.f("ix_invariant_verification_results_invariant_id"),
        "invariant_verification_results",
        ["invariant_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_invariant_verification_results_call_id"),
        "invariant_verification_results",
        ["call_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_invariant_verification_results_status"),
        "invariant_verification_results",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_invariant_verification_results_verified_at"),
        "invariant_verification_results",
        ["verified_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_invariant_verification_results_verified_at"),
        table_name="invariant_verification_results",
    )
    op.drop_index(
        op.f("ix_invariant_verification_results_status"),
        table_name="invariant_verification_results",
    )
    op.drop_index(
        op.f("ix_invariant_verification_results_call_id"),
        table_name="invariant_verification_results",
    )
    op.drop_index(
        op.f("ix_invariant_verification_results_invariant_id"),
        table_name="invariant_verification_results",
    )
    op.drop_table("invariant_verification_results")
    op.drop_index(op.f("ix_invariants_is_active"), table_name="invariants")
    op.drop_index(op.f("ix_invariants_code"), table_name="invariants")
    op.drop_table("invariants")
