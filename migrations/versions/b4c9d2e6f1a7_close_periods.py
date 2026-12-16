"""Monthly close: periods and the exceptions that block them

The atom of Zeno Books. A period is a month of one business's books; an
exception is one detected thing standing between that month and a clean
close. Unique constraints make detection idempotent and stop a business having
two competing closes for the same month.

Revision ID: b4c9d2e6f1a7
Revises: a3f7e91c5d84
Create Date: 2026-09-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = 'b4c9d2e6f1a7'
down_revision = 'a3f7e91c5d84'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'close_periods',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('period_start', sa.Date(), nullable=False),
        sa.Column('period_end', sa.Date(), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='open'),
        sa.Column('opened_at', sa.DateTime(), nullable=False),
        sa.Column('submitted_at', sa.DateTime(), nullable=True),
        sa.Column('closed_at', sa.DateTime(), nullable=True),
        sa.Column('closed_by', sa.String(length=64), nullable=True),
        sa.Column('reopened_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('snapshot', JSONB(), nullable=True),
        sa.UniqueConstraint('user_id', 'period_start', name='uq_close_period_user_month'),
    )
    op.create_index('ix_close_periods_user_id', 'close_periods', ['user_id'])
    op.create_index('ix_close_periods_status', 'close_periods', ['status'])

    op.create_table(
        'close_exceptions',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('close_period_id', UUID(as_uuid=True),
                  sa.ForeignKey('close_periods.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('kind', sa.String(length=40), nullable=False),
        sa.Column('severity', sa.String(length=20), nullable=False),
        sa.Column('subject_type', sa.String(length=40), nullable=False),
        sa.Column('subject_id', UUID(as_uuid=True), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='open'),
        sa.Column('message', sa.String(length=255), nullable=False),
        sa.Column('detail', JSONB(), nullable=True),
        sa.Column('resolution_note', sa.Text(), nullable=True),
        sa.Column('resolved_by', sa.String(length=64), nullable=True),
        sa.Column('resolved_at', sa.DateTime(), nullable=True),
        sa.Column('detected_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('close_period_id', 'kind', 'subject_type', 'subject_id',
                            name='uq_close_exception_identity'),
    )
    op.create_index('ix_close_exceptions_close_period_id', 'close_exceptions', ['close_period_id'])
    op.create_index('ix_close_exceptions_user_id', 'close_exceptions', ['user_id'])
    op.create_index('ix_close_exceptions_status', 'close_exceptions', ['status'])


def downgrade():
    op.drop_index('ix_close_exceptions_status', table_name='close_exceptions')
    op.drop_index('ix_close_exceptions_user_id', table_name='close_exceptions')
    op.drop_index('ix_close_exceptions_close_period_id', table_name='close_exceptions')
    op.drop_table('close_exceptions')
    op.drop_index('ix_close_periods_status', table_name='close_periods')
    op.drop_index('ix_close_periods_user_id', table_name='close_periods')
    op.drop_table('close_periods')
