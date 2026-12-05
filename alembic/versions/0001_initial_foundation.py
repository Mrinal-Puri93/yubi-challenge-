"""Initial foundation baseline revision.

Revision ID: 0001_initial_foundation
Revises:
Create Date: 2026-12-04 00:00:00.000000
"""

from typing import Sequence, Union

revision: str = "0001_initial_foundation"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Phase 0 baseline migration; domain tables are added in Phase 1+.
    pass


def downgrade() -> None:
    pass
