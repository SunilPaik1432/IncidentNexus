"""Hardening indexes and outbox claimed_at column

Revision ID: 002_hardening_indexes
Revises: 001_initial_schema
Create Date: 2026-12-24
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "002_hardening_indexes"
down_revision: Union[str, None] = "001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "notification_outbox",
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_incidents_status_created", "incidents", ["status", "created_at"])
    op.create_index("ix_incidents_owner_status", "incidents", ["owner_id", "status"])
    op.create_index("ix_incidents_ack_deadline", "incidents", ["ack_deadline"])
    op.create_index("ix_incidents_resolve_deadline", "incidents", ["resolve_deadline"])
    op.create_index(
        "ix_outbox_recipient_channel_created",
        "notification_outbox",
        ["recipient_user_id", "channel", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_outbox_recipient_channel_created", table_name="notification_outbox")
    op.drop_index("ix_incidents_resolve_deadline", table_name="incidents")
    op.drop_index("ix_incidents_ack_deadline", table_name="incidents")
    op.drop_index("ix_incidents_owner_status", table_name="incidents")
    op.drop_index("ix_incidents_status_created", table_name="incidents")
    op.drop_column("notification_outbox", "claimed_at")
