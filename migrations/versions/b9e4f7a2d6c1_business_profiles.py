"""Business profiles for Zeno Books eligibility, and pilot overrides

A business's own answers decide whether Zeno Books fits it. When a founder
starts a Books pilot for a business that does not fit, the written reason is
kept on the grant.

Revision ID: b9e4f7a2d6c1
Revises: a8d3e6f2c9b4
Create Date: 2026-09-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = 'b9e4f7a2d6c1'
down_revision = 'a8d3e6f2c9b4'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'business_profiles',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('entity_type', sa.String(length=30), nullable=False),
        sa.Column('country', sa.String(length=2), nullable=False),
        sa.Column('primary_currency', sa.String(length=3), nullable=False),
        sa.Column('has_employees', sa.Boolean(), nullable=False),
        sa.Column('holds_inventory', sa.Boolean(), nullable=False),
        sa.Column('multiple_currencies', sa.Boolean(), nullable=False),
        sa.Column('answered_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('user_id', name='uq_business_profiles_user_id'),
    )
    op.add_column('plan_grants', sa.Column('eligibility_override', sa.Text(), nullable=True))


def downgrade():
    op.drop_column('plan_grants', 'eligibility_override')
    op.drop_table('business_profiles')
