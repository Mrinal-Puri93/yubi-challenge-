"""Create users, security_audit_logs, and call audio integrity/retention columns.

Revision ID: 0010_security_auth_audit_retention
Revises: 0009_scalability_indexes_and_queues
Create Date: 2026-12-04 12:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0010_security_auth_audit_retention"
down_revision: Union[str, Sequence[str], None] = "0009_scalability_indexes_and_queues"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSONVariant = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=24), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("username", name=op.f("uq_users_username")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.create_index("ix_users_username", "users", ["username"])
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_role", "users", ["role"])
    op.create_index("ix_users_is_active", "users", ["is_active"])

    op.create_table(
        "security_audit_logs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("actor_username", sa.String(length=64), nullable=False),
        sa.Column("actor_role", sa.String(length=24), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("resource_type", sa.String(length=48), nullable=False),
        sa.Column("resource_id", sa.String(length=120), nullable=True),
        sa.Column("outcome", sa.String(length=24), nullable=False),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("details_json", JSONVariant, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_security_audit_logs")),
    )
    op.create_index(
        "ix_security_audit_logs_actor_username",
        "security_audit_logs",
        ["actor_username"],
    )
    op.create_index(
        "ix_security_audit_logs_action", "security_audit_logs", ["action"]
    )
    op.create_index(
        "ix_security_audit_logs_outcome", "security_audit_logs", ["outcome"]
    )
    op.create_index(
        "ix_sec_audit_actor_created",
        "security_audit_logs",
        ["actor_username", "created_at"],
    )
    op.create_index(
        "ix_sec_audit_action_outcome",
        "security_audit_logs",
        ["action", "outcome", "created_at"],
    )

    op.add_column("calls", sa.Column("file_sha256", sa.String(length=64), nullable=True))
    op.add_column(
        "calls",
        sa.Column("retention_expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "calls", sa.Column("purged_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_index("ix_calls_retention_expires_at", "calls", ["retention_expires_at"])


def downgrade() -> None:
    op.drop_index("ix_calls_retention_expires_at", table_name="calls")
    op.drop_column("calls", "purged_at")
    op.drop_column("calls", "retention_expires_at")
    op.drop_column("calls", "file_sha256")

    op.drop_index("ix_sec_audit_action_outcome", table_name="security_audit_logs")
    op.drop_index("ix_sec_audit_actor_created", table_name="security_audit_logs")
    op.drop_index("ix_security_audit_logs_outcome", table_name="security_audit_logs")
    op.drop_index("ix_security_audit_logs_action", table_name="security_audit_logs")
    op.drop_index(
        "ix_security_audit_logs_actor_username", table_name="security_audit_logs"
    )
    op.drop_table("security_audit_logs")

    op.drop_index("ix_users_is_active", table_name="users")
    op.drop_index("ix_users_role", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_index("ix_users_username", table_name="users")
    op.drop_table("users")
