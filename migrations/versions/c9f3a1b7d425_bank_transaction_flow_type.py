"""Classify bank inflows so income can be separated from transfers

Zeno modelled expenses only. Estimating what a self-employed person should
set aside for tax needs income too, and the hard part is not finding deposits
-- it is knowing which ones are business income. A transfer between the
customer's own accounts, a refund, or payroll from an employer counted as
income would inflate the set-aside, which is worse than not answering.

flow_source records whether a rule or a human decided, so a later sync never
overwrites a customer's own correction.

Revision ID: c9f3a1b7d425
Revises: b8e2d4f6c319
Create Date: 2026-09-02
"""
from alembic import op
import sqlalchemy as sa

revision = 'c9f3a1b7d425'
down_revision = 'b8e2d4f6c319'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('bank_transactions', sa.Column('flow_type', sa.String(length=20), nullable=True))
    op.add_column('bank_transactions', sa.Column('flow_confidence', sa.Numeric(3, 2), nullable=True))
    op.add_column('bank_transactions', sa.Column('flow_reason', sa.String(length=255), nullable=True))
    op.add_column('bank_transactions', sa.Column('flow_source', sa.String(length=10), nullable=True))
    op.create_index('idx_bank_txn_flow_type', 'bank_transactions', ['flow_type'])


def downgrade():
    op.drop_index('idx_bank_txn_flow_type', table_name='bank_transactions')
    op.drop_column('bank_transactions', 'flow_source')
    op.drop_column('bank_transactions', 'flow_reason')
    op.drop_column('bank_transactions', 'flow_confidence')
    op.drop_column('bank_transactions', 'flow_type')
