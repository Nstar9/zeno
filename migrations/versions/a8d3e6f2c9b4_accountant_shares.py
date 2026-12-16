"""Accountant shares: private, expiring links to one year of books

A customer can send an accountant a link to a year of their books. Only the
token's hash is stored; every use is recorded with a keyed visitor hash rather
than an IP address.

Revision ID: a8d3e6f2c9b4
Revises: f9a4c2e7b3d8
Create Date: 2026-09-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = 'a8d3e6f2c9b4'
down_revision = 'f9a4c2e7b3d8'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'accountant_shares',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('year', sa.Integer(), nullable=False),
        sa.Column('label', sa.String(length=120), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('revoked_at', sa.DateTime(), nullable=True),
        sa.Column('last_viewed_at', sa.DateTime(), nullable=True),
        sa.UniqueConstraint('token_hash', name='uq_accountant_shares_token_hash'),
    )
    op.create_index('ix_accountant_shares_user_id', 'accountant_shares', ['user_id'])

    op.create_table(
        'accountant_share_views',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('share_id', UUID(as_uuid=True),
                  sa.ForeignKey('accountant_shares.id', ondelete='CASCADE'), nullable=False),
        sa.Column('action', sa.String(length=20), nullable=False),
        sa.Column('visitor', sa.String(length=16), nullable=False),
        sa.Column('user_agent', sa.String(length=160), nullable=True),
        sa.Column('at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_accountant_share_views_share_id', 'accountant_share_views', ['share_id'])
    op.create_index('ix_accountant_share_views_at', 'accountant_share_views', ['at'])


def downgrade():
    op.drop_index('ix_accountant_share_views_at', table_name='accountant_share_views')
    op.drop_index('ix_accountant_share_views_share_id', table_name='accountant_share_views')
    op.drop_table('accountant_share_views')
    op.drop_index('ix_accountant_shares_user_id', table_name='accountant_shares')
    op.drop_table('accountant_shares')
