"""Business members: staff and accountants acting in a business's books

Revision ID: f6c2d8e4b9a1
Revises: e5b9c3d7a1f4
Create Date: 2026-09-15
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = 'f6c2d8e4b9a1'
down_revision = 'e5b9c3d7a1f4'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'business_members',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('business_id', UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('member_id', UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=True),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('role', sa.String(length=20), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=True),
        sa.Column('invited_by', UUID(as_uuid=True), nullable=True),
        sa.Column('invited_at', sa.DateTime(), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('accepted_at', sa.DateTime(), nullable=True),
        sa.Column('revoked_at', sa.DateTime(), nullable=True),
        sa.UniqueConstraint('token_hash', name='uq_business_members_token_hash'),
    )
    op.create_index('ix_business_members_business_id', 'business_members', ['business_id'])
    op.create_index('ix_business_members_member_id', 'business_members', ['member_id'])
    op.create_index('ix_business_members_business_email', 'business_members', ['business_id', 'email'])


def downgrade():
    op.drop_table('business_members')
