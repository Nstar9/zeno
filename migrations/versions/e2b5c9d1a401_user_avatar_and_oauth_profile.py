"""Add avatar_url for OAuth profile photos; auth_provider columns may already exist.

Revision ID: e2b5c9d1a401
Revises: d1a4e8b2c903
Create Date: 2026-07-25 20:50:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = 'e2b5c9d1a401'
down_revision = 'd1a4e8b2c903'
branch_labels = None
depends_on = None


def _has_column(table, column):
    bind = op.get_bind()
    insp = inspect(bind)
    return column in {c['name'] for c in insp.get_columns(table)}


def upgrade():
    if not _has_column('users', 'auth_provider'):
        op.add_column('users', sa.Column('auth_provider', sa.String(length=50), nullable=True))
    if not _has_column('users', 'provider_id'):
        op.add_column('users', sa.Column('provider_id', sa.String(length=255), nullable=True))
    if not _has_column('users', 'avatar_url'):
        op.add_column('users', sa.Column('avatar_url', sa.String(length=512), nullable=True))


def downgrade():
    if _has_column('users', 'avatar_url'):
        op.drop_column('users', 'avatar_url')
