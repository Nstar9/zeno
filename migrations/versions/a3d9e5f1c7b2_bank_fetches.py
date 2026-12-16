"""Bank fetches: one row per provider fetch, for cost accounting

Revision ID: a3d9e5f1c7b2
Revises: f6c2d8e4b9a1
Create Date: 2026-09-15
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = 'a3d9e5f1c7b2'
down_revision = 'f6c2d8e4b9a1'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'bank_fetches',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('connection_id', UUID(as_uuid=True), sa.ForeignKey('bank_connections.id', ondelete='SET NULL'), nullable=True),
        sa.Column('provider', sa.String(length=20), nullable=False),
        sa.Column('fetched_at', sa.DateTime(), nullable=False),
        sa.Column('transactions_added', sa.Integer(), nullable=False),
        sa.Column('cost', sa.Numeric(10, 4), nullable=False),
        sa.Column('currency', sa.String(length=3), nullable=False),
        sa.Column('forced', sa.Boolean(), nullable=False),
        sa.Column('outcome', sa.String(length=20), nullable=False),
    )
    op.create_index('ix_bank_fetches_user_id', 'bank_fetches', ['user_id'])
    op.create_index('ix_bank_fetches_provider', 'bank_fetches', ['provider'])
    op.create_index('ix_bank_fetches_fetched_at', 'bank_fetches', ['fetched_at'])


def downgrade():
    op.drop_table('bank_fetches')
