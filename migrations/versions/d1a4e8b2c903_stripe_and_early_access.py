"""Add early_access_leads table and stripe_subscription_id on users.

Revision ID: d1a4e8b2c903
Revises: c4e8f2b7a911
Create Date: 2026-07-25 18:30:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'd1a4e8b2c903'
down_revision = 'c4e8f2b7a911'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('users', sa.Column('stripe_subscription_id', sa.String(length=255), nullable=True))
    op.create_unique_constraint('users_stripe_subscription_id_key', 'users', ['stripe_subscription_id'])

    op.create_table(
        'early_access_leads',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=True),
        sa.Column('company', sa.String(length=255), nullable=True),
        sa.Column('source', sa.String(length=100), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email'),
    )
    op.create_index('ix_early_access_leads_email', 'early_access_leads', ['email'], unique=True)


def downgrade():
    op.drop_index('ix_early_access_leads_email', table_name='early_access_leads')
    op.drop_table('early_access_leads')
    op.drop_constraint('users_stripe_subscription_id_key', 'users', type_='unique')
    op.drop_column('users', 'stripe_subscription_id')
