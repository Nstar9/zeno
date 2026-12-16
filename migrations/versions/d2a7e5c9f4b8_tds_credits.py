"""TDS credits: tax withheld by a customer's clients, from Form 26AS

Revision ID: d2a7e5c9f4b8
Revises: c1f8d4b9e2a7
Create Date: 2026-09-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = 'd2a7e5c9f4b8'
down_revision = 'c1f8d4b9e2a7'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'tds_credits',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('tax_year', sa.Integer(), nullable=False),
        sa.Column('source', sa.String(length=20), nullable=False),
        sa.Column('fingerprint', sa.String(length=64), nullable=True),
        sa.Column('deductor_name', sa.String(length=255), nullable=False),
        sa.Column('deductor_tan', sa.String(length=10), nullable=True),
        sa.Column('section', sa.String(length=10), nullable=True),
        sa.Column('transaction_date', sa.Date(), nullable=True),
        sa.Column('amount_paid', sa.Numeric(12, 2), nullable=True),
        sa.Column('tds_deducted', sa.Numeric(12, 2), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('fingerprint', name='uq_tds_credits_fingerprint'),
    )
    op.create_index('ix_tds_credits_user_year', 'tds_credits', ['user_id', 'tax_year'])


def downgrade():
    op.drop_index('ix_tds_credits_user_year', table_name='tds_credits')
    op.drop_table('tds_credits')
