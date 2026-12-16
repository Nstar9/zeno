"""Track sent reminders so a daily sweep cannot email the same thing twice

The estimated-tax deadline sweep runs every day. Without a record of what has
already gone out, a customer fourteen days from a deadline would be emailed
every morning until it passed. The unique constraint on reminder_key is the
feature.

Revision ID: d1c8b5a2e746
Revises: c9f3a1b7d425
Create Date: 2026-09-02
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = 'd1c8b5a2e746'
down_revision = 'c9f3a1b7d425'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'sent_reminders',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('reminder_key', sa.String(length=255), nullable=False),
        sa.Column('kind', sa.String(length=50), nullable=False),
        sa.Column('sent_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('reminder_key', name='uq_sent_reminder_key'),
    )
    op.create_index('idx_sent_reminder_user', 'sent_reminders', ['user_id'])
    op.create_index('idx_sent_reminder_kind', 'sent_reminders', ['kind'])


def downgrade():
    op.drop_index('idx_sent_reminder_kind', table_name='sent_reminders')
    op.drop_index('idx_sent_reminder_user', table_name='sent_reminders')
    op.drop_table('sent_reminders')
