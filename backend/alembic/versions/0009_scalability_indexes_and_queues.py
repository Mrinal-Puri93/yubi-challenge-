"""Add composite performance indexes, task_jobs table, and dead_letter_tasks table.

Revision ID: 0009_scalability_indexes_and_queues
Revises: 0008_live_monitoring_alerts
Create Date: 2026-12-04 11:15:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0009_scalability_indexes_and_queues"
down_revision: Union[str, Sequence[str], None] = "0008_live_monitoring_alerts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSONVariant = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "task_jobs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("celery_task_id", sa.String(length=120), nullable=True),
        sa.Column("queue_name", sa.String(length=48), nullable=False),
        sa.Column("task_name", sa.String(length=120), nullable=False),
        sa.Column("call_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("max_retries", sa.Integer(), nullable=False),
        sa.Column("worker_hostname", sa.String(length=120), nullable=True),
        sa.Column("queue_wait_ms", sa.Float(), nullable=True),
        sa.Column("processing_ms", sa.Float(), nullable=True),
        sa.Column("payload_json", JSONVariant, nullable=False),
        sa.Column("result_json", JSONVariant, nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("enqueued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_task_jobs")),
        sa.UniqueConstraint("celery_task_id", name=op.f("uq_task_jobs_celery_task_id")),
    )
    op.create_index("ix_task_jobs_queue_name", "task_jobs", ["queue_name"])
    op.create_index("ix_task_jobs_task_name", "task_jobs", ["task_name"])
    op.create_index("ix_task_jobs_call_id", "task_jobs", ["call_id"])
    op.create_index("ix_task_jobs_status", "task_jobs", ["status"])
    op.create_index(
        "ix_task_jobs_queue_status_created",
        "task_jobs",
        ["queue_name", "status", "created_at"],
    )
    op.create_index("ix_task_jobs_call_task", "task_jobs", ["call_id", "task_name"])

    op.create_table(
        "dead_letter_tasks",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("task_job_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("celery_task_id", sa.String(length=120), nullable=True),
        sa.Column("original_queue", sa.String(length=48), nullable=False),
        sa.Column("task_name", sa.String(length=120), nullable=False),
        sa.Column("call_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("payload_json", JSONVariant, nullable=False),
        sa.Column("error_type", sa.String(length=120), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=False),
        sa.Column("traceback_excerpt", sa.Text(), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("requeued_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failed_at", sa.DateTime(timezone=True), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name=op.f("pk_dead_letter_tasks")),
    )
    op.create_index("ix_dead_letter_tasks_task_job_id", "dead_letter_tasks", ["task_job_id"])
    op.create_index("ix_dead_letter_tasks_original_queue", "dead_letter_tasks", ["original_queue"])
    op.create_index("ix_dead_letter_tasks_call_id", "dead_letter_tasks", ["call_id"])
    op.create_index("ix_dead_letter_tasks_status", "dead_letter_tasks", ["status"])
    op.create_index("ix_dead_letter_tasks_failed_at", "dead_letter_tasks", ["failed_at"])
    op.create_index("ix_dlq_status_failed", "dead_letter_tasks", ["status", "failed_at"])
    op.create_index("ix_dlq_queue_status", "dead_letter_tasks", ["original_queue", "status"])

    # Composite indexes for frequently queried columns across Calls, Safety, Invariants, Monitoring
    op.create_index("ix_calls_status_created_at", "calls", ["status", "created_at"])
    op.create_index("ix_calls_agent_name_created_at", "calls", ["agent_name", "created_at"])
    op.create_index(
        "ix_safety_eval_call_evaluated_at",
        "safety_evaluations",
        ["call_id", "evaluated_at"],
    )
    op.create_index(
        "ix_safety_eval_risk_evaluated_at",
        "safety_evaluations",
        ["overall_risk", "evaluated_at"],
    )
    op.create_index(
        "ix_safety_viol_sev_cat_eval",
        "safety_violations",
        ["severity", "violation_category", "evaluated_at"],
    )
    op.create_index(
        "ix_safety_viol_call_eval",
        "safety_violations",
        ["call_id", "evaluated_at"],
    )
    op.create_index(
        "ix_inv_res_call_inv_verified",
        "invariant_verification_results",
        ["call_id", "invariant_id", "verified_at"],
    )
    op.create_index(
        "ix_inv_res_status_verified",
        "invariant_verification_results",
        ["status", "verified_at"],
    )
    op.create_index(
        "ix_mon_alerts_status_sev_triggered",
        "monitoring_alerts",
        ["status", "severity", "triggered_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_mon_alerts_status_sev_triggered", table_name="monitoring_alerts")
    op.drop_index("ix_inv_res_status_verified", table_name="invariant_verification_results")
    op.drop_index("ix_inv_res_call_inv_verified", table_name="invariant_verification_results")
    op.drop_index("ix_safety_viol_call_eval", table_name="safety_violations")
    op.drop_index("ix_safety_viol_sev_cat_eval", table_name="safety_violations")
    op.drop_index("ix_safety_eval_risk_evaluated_at", table_name="safety_evaluations")
    op.drop_index("ix_safety_eval_call_evaluated_at", table_name="safety_evaluations")
    op.drop_index("ix_calls_agent_name_created_at", table_name="calls")
    op.drop_index("ix_calls_status_created_at", table_name="calls")

    op.drop_index("ix_dlq_queue_status", table_name="dead_letter_tasks")
    op.drop_index("ix_dlq_status_failed", table_name="dead_letter_tasks")
    op.drop_index("ix_dead_letter_tasks_failed_at", table_name="dead_letter_tasks")
    op.drop_index("ix_dead_letter_tasks_status", table_name="dead_letter_tasks")
    op.drop_index("ix_dead_letter_tasks_call_id", table_name="dead_letter_tasks")
    op.drop_index("ix_dead_letter_tasks_original_queue", table_name="dead_letter_tasks")
    op.drop_index("ix_dead_letter_tasks_task_job_id", table_name="dead_letter_tasks")
    op.drop_table("dead_letter_tasks")

    op.drop_index("ix_task_jobs_call_task", table_name="task_jobs")
    op.drop_index("ix_task_jobs_queue_status_created", table_name="task_jobs")
    op.drop_index("ix_task_jobs_status", table_name="task_jobs")
    op.drop_index("ix_task_jobs_call_id", table_name="task_jobs")
    op.drop_index("ix_task_jobs_task_name", table_name="task_jobs")
    op.drop_index("ix_task_jobs_queue_name", table_name="task_jobs")
    op.drop_table("task_jobs")
