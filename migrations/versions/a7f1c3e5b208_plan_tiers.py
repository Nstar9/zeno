"""Add plan_tier and plan_interval to users (three-tier pricing)

Introduces the free / tax / books model.

Existing $8 Pro subscribers are left with plan_tier NULL on purpose. An
active subscription with no plan_tier resolves to the tax tier at the legacy
$8 price (utils/plan_limits._resolve_tier), so nobody loses a feature and
nobody gets re-priced.

Revision ID: a7f1c3e5b208
Revises: f3a8c2d1e904
Create Date: 2026-09-02
"""
from alembic import op
import sqlalchemy as sa

revision = 'a7f1c3e5b208'
down_revision = 'f3a8c2d1e904'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('users', sa.Column('plan_tier', sa.String(length=20), nullable=True))
    op.add_column('users', sa.Column('plan_interval', sa.String(length=20), nullable=True))
    op.create_index('idx_user_plan_tier', 'users', ['plan_tier'])


def downgrade():
    op.drop_index('idx_user_plan_tier', table_name='users')
    op.drop_column('users', 'plan_interval')
    op.drop_column('users', 'plan_tier')
