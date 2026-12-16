"""Close agents: requests to customers, their items, agent runs, WhatsApp opt-in

A close request is what Zeno needs from a customer to close one month; its
items tie each ask to the exception it would settle. Agent runs record what
each run of a close agent did, including the runs that did nothing.

Revision ID: c6d1f4a8b2e3
Revises: b4c9d2e6f1a7
Create Date: 2026-09-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = 'c6d1f4a8b2e3'
down_revision = 'b4c9d2e6f1a7'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('users', sa.Column('whatsapp_number', sa.String(length=20), nullable=True))
    op.add_column('users', sa.Column('whatsapp_opt_in_at', sa.DateTime(), nullable=True))

    op.create_table(
        'close_requests',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('close_period_id', UUID(as_uuid=True),
                  sa.ForeignKey('close_periods.id', ondelete='CASCADE'), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('token_encrypted', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='open'),
        sa.Column('sends', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('first_sent_at', sa.DateTime(), nullable=True),
        sa.Column('last_sent_at', sa.DateTime(), nullable=True),
        sa.Column('last_channels', JSONB(), nullable=True),
        sa.Column('last_send_error', sa.String(length=255), nullable=True),
        sa.Column('reminders_stopped_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('satisfied_at', sa.DateTime(), nullable=True),
        sa.UniqueConstraint('close_period_id', name='uq_close_requests_close_period_id'),
        sa.UniqueConstraint('token_hash', name='uq_close_requests_token_hash'),
    )
    op.create_index('ix_close_requests_user_id', 'close_requests', ['user_id'])
    op.create_index('ix_close_requests_status', 'close_requests', ['status'])

    op.create_table(
        'close_request_items',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('request_id', UUID(as_uuid=True),
                  sa.ForeignKey('close_requests.id', ondelete='CASCADE'), nullable=False),
        sa.Column('close_exception_id', UUID(as_uuid=True),
                  sa.ForeignKey('close_exceptions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('kind', sa.String(length=40), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='open'),
        sa.Column('proposal', JSONB(), nullable=True),
        sa.Column('response', JSONB(), nullable=True),
        sa.Column('responded_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('request_id', 'close_exception_id', name='uq_close_request_item'),
    )
    op.create_index('ix_close_request_items_request_id', 'close_request_items', ['request_id'])
    op.create_index('ix_close_request_items_close_exception_id', 'close_request_items',
                    ['close_exception_id'])
    op.create_index('ix_close_request_items_user_id', 'close_request_items', ['user_id'])
    op.create_index('ix_close_request_items_status', 'close_request_items', ['status'])

    op.create_table(
        'agent_runs',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=True),
        sa.Column('close_period_id', UUID(as_uuid=True),
                  sa.ForeignKey('close_periods.id', ondelete='CASCADE'), nullable=True),
        sa.Column('agent', sa.String(length=30), nullable=False),
        sa.Column('trigger', sa.String(length=20), nullable=False, server_default='schedule'),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='ok'),
        sa.Column('started_at', sa.DateTime(), nullable=False),
        sa.Column('finished_at', sa.DateTime(), nullable=True),
        sa.Column('summary', JSONB(), nullable=True),
        sa.Column('error', sa.Text(), nullable=True),
    )
    op.create_index('ix_agent_runs_user_id', 'agent_runs', ['user_id'])
    op.create_index('ix_agent_runs_close_period_id', 'agent_runs', ['close_period_id'])


def downgrade():
    op.drop_index('ix_agent_runs_close_period_id', table_name='agent_runs')
    op.drop_index('ix_agent_runs_user_id', table_name='agent_runs')
    op.drop_table('agent_runs')

    op.drop_index('ix_close_request_items_status', table_name='close_request_items')
    op.drop_index('ix_close_request_items_user_id', table_name='close_request_items')
    op.drop_index('ix_close_request_items_close_exception_id', table_name='close_request_items')
    op.drop_index('ix_close_request_items_request_id', table_name='close_request_items')
    op.drop_table('close_request_items')

    op.drop_index('ix_close_requests_status', table_name='close_requests')
    op.drop_index('ix_close_requests_user_id', table_name='close_requests')
    op.drop_table('close_requests')

    op.drop_column('users', 'whatsapp_opt_in_at')
    op.drop_column('users', 'whatsapp_number')
