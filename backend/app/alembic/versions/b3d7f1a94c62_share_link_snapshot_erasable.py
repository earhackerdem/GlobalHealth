"""A dead share link keeps no snapshot: the column may be NULL

Revision ID: b3d7f1a94c62
Revises: e8a1c3f5b907
Create Date: 2026-12-17

"""

import sqlalchemy as sa
from alembic import op

revision = "b3d7f1a94c62"
down_revision = "e8a1c3f5b907"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("share_link", "snapshot", existing_type=sa.String(), nullable=True)
    # Links already dead (revoked) have nothing left to serve.
    op.execute("UPDATE share_link SET snapshot = NULL WHERE revoked_at IS NOT NULL")


def downgrade() -> None:
    op.execute("UPDATE share_link SET snapshot = '' WHERE snapshot IS NULL")
    op.alter_column(
        "share_link", "snapshot", existing_type=sa.String(), nullable=False
    )
