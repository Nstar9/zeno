"""Add savings_goals table for Phase 2 goal tracking."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'f3a8c2d1e904'
down_revision = 'e2b5c9d1a401'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'savings_goals',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(120), nullable=False),
        sa.Column('template', sa.String(40), nullable=False, server_default='custom'),
        sa.Column('target_amount', sa.Numeric(10, 2), nullable=False),
        sa.Column('saved_amount', sa.Numeric(10, 2), nullable=False, server_default='0'),
        sa.Column('target_date', sa.Date(), nullable=True),
        sa.Column('category', sa.String(100), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('now()')),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('now()')),
        sa.CheckConstraint('target_amount > 0', name='check_goal_target_positive'),
        sa.CheckConstraint('saved_amount >= 0', name='check_goal_saved_non_negative'),
    )
    op.create_index('idx_savings_goal_user', 'savings_goals', ['user_id'])


def downgrade():
    op.drop_index('idx_savings_goal_user', table_name='savings_goals')
    op.drop_table('savings_goals')
