"""Append-only ledger of how every number came to be what it is

State says the vendor is "Blue Bottle Coffee". It cannot say who decided
that, how sure they were, or what it said before. For an expense tracker that
is fine; for a bookkeeping service it is disqualifying -- you cannot close a
month you cannot prove.

The trigger is the point of this migration, not the table. An audit trail
that can be quietly rewritten is not an audit trail, so append-only is
enforced by the database rather than promised by the application. UPDATE and
DELETE on ledger_events raise.

Deliberately done now, while the production database is effectively empty:
every customer who signs up from here adds rows that would need backfilling,
so this is the cheapest moment this will ever be.

Revision ID: a3f7e91c5d84
Revises: f2b6d8e3a951
Create Date: 2026-09-06
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = 'a3f7e91c5d84'
down_revision = 'f2b6d8e3a951'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'ledger_events',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=True),
        sa.Column('subject_type', sa.String(length=40), nullable=False),
        sa.Column('subject_id', UUID(as_uuid=True), nullable=True),
        sa.Column('action', sa.String(length=20), nullable=False),
        sa.Column('field', sa.String(length=60), nullable=True),
        sa.Column('old_value', sa.Text(), nullable=True),
        sa.Column('new_value', sa.Text(), nullable=True),
        sa.Column('actor_kind', sa.String(length=20), nullable=False),
        sa.Column('actor_id', sa.String(length=64), nullable=True),
        sa.Column('reason', sa.String(length=255), nullable=True),
        sa.Column('detail', JSONB(), nullable=True),
        sa.Column('occurred_at', sa.DateTime(), nullable=False),
    )
    op.create_index('idx_ledger_subject', 'ledger_events',
                    ['subject_type', 'subject_id', 'occurred_at'])
    op.create_index('idx_ledger_user_time', 'ledger_events', ['user_id', 'occurred_at'])

    # Append-only, enforced. Note this deliberately does NOT block DELETE
    # cascading from users: a customer exercising their right to erasure must
    # actually erase, and an audit trail is not an excuse to keep their data.
    # The cascade runs as a DELETE on users, and the row-level trigger below
    # fires only on direct statements against ledger_events.
    # Defined in utils/ledger so the test schema enforces exactly what
    # production does. A guarantee only production has is a guarantee no test
    # can prove.
    from utils.ledger import APPEND_ONLY_DDL

    op.execute(APPEND_ONLY_DDL)


def downgrade():
    op.execute('DROP TRIGGER IF EXISTS zeno_ledger_no_update ON ledger_events;')
    op.execute('DROP FUNCTION IF EXISTS zeno_ledger_is_append_only();')
    op.drop_index('idx_ledger_user_time', table_name='ledger_events')
    op.drop_index('idx_ledger_subject', table_name='ledger_events')
    op.drop_table('ledger_events')
