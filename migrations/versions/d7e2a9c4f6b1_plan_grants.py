"""Pilot customers: plan grants and when a pilot ends

A pilot gets a plan for a fixed time with no billing behind it. The grant row
records who gave it, why and until when; users.pilot_ends_at is what plan
resolution reads, so checking entitlement stays a column read, not a query.

Revision ID: d7e2a9c4f6b1
Revises: c6d1f4a8b2e3
Create Date: 2026-09-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = 'd7e2a9c4f6b1'
down_revision = 'c6d1f4a8b2e3'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('users', sa.Column('pilot_ends_at', sa.DateTime(), nullable=True))

    op.create_table(
        'plan_grants',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('tier', sa.String(length=20), nullable=False),
        sa.Column('reason', sa.Text(), nullable=False),
        sa.Column('granted_by', sa.String(length=64), nullable=False),
        sa.Column('granted_at', sa.DateTime(), nullable=False),
        sa.Column('ends_at', sa.DateTime(), nullable=False),
        sa.Column('ended_at', sa.DateTime(), nullable=True),
        sa.Column('ended_by', sa.String(length=64), nullable=True),
        sa.Column('end_reason', sa.Text(), nullable=True),
    )
    op.create_index('ix_plan_grants_user_id', 'plan_grants', ['user_id'])


def downgrade():
    op.drop_index('ix_plan_grants_user_id', table_name='plan_grants')
    op.drop_table('plan_grants')
    op.drop_column('users', 'pilot_ends_at')
