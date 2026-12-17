"""Share links for the doctor summary; sensitive flag on medicines

Revision ID: e8a1c3f5b907
Revises: c4a9e1d7b2f5
Create Date: 2026-12-17

"""

import sqlalchemy as sa
from alembic import op

revision = "e8a1c3f5b907"
down_revision = "c4a9e1d7b2f5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Nullable without backfill: NULL reads as "not sensitive" (EncryptedBool).
    op.add_column(
        "health_record_medicine", sa.Column("sensitive", sa.String(), nullable=True)
    )
    op.create_table(
        "share_link",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("snapshot", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_share_link_user_id", "share_link", ["user_id"])
    op.create_table(
        "share_link_access",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("link_id", sa.Uuid(), nullable=False),
        sa.Column("resource", sa.String(length=32), nullable=False),
        sa.Column("accessed_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["link_id"], ["share_link.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_share_link_access_link_id", "share_link_access", ["link_id"])


def downgrade() -> None:
    op.drop_table("share_link_access")
    op.drop_table("share_link")
    op.drop_column("health_record_medicine", "sensitive")
