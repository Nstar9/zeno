"""Add auth_provider and provider_id columns to users table

Revision ID: add_auth_provider_001
Revises: cffeb177ffd4
Create Date: 2025-11-10 20:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'add_auth_provider_001'
down_revision = 'cffeb177ffd4'
branch_labels = None
depends_on = None


def upgrade():
    # Add auth_provider column
    op.add_column('users', sa.Column('auth_provider', sa.String(length=50), nullable=True))
    
    # Add provider_id column
    op.add_column('users', sa.Column('provider_id', sa.String(length=255), nullable=True))


def downgrade():
    # Remove columns in reverse order
    op.drop_column('users', 'provider_id')
    op.drop_column('users', 'auth_provider')





