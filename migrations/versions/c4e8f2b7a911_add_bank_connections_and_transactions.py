"""Add bank_connections and bank_transactions tables for the catch feature

Revision ID: c4e8f2b7a911
Revises: b7d3e9a1c4f2
Create Date: 2026-07-15 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'c4e8f2b7a911'
down_revision = 'b7d3e9a1c4f2'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'bank_connections',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('plaid_item_id', sa.String(length=255), nullable=False, unique=True),
        sa.Column('access_token_encrypted', sa.Text(), nullable=False),
        sa.Column('institution_name', sa.String(length=255), nullable=True),
        sa.Column('sync_cursor', sa.Text(), nullable=True),
        sa.Column('last_synced_at', sa.DateTime(), nullable=True),
        sa.Column('status', sa.String(length=50), nullable=False, server_default='active'),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )

    op.create_table(
        'bank_transactions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('connection_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('bank_connections.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('plaid_transaction_id', sa.String(length=255), nullable=False, unique=True),
        sa.Column('name', sa.String(length=255), nullable=True),
        sa.Column('merchant_name', sa.String(length=255), nullable=True),
        sa.Column('amount', sa.Numeric(10, 2), nullable=False),
        sa.Column('iso_currency', sa.String(length=3), nullable=True, server_default='USD'),
        sa.Column('date', sa.Date(), nullable=False, index=True),
        sa.Column('pending', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        sa.Column('match_status', sa.String(length=20), nullable=False, server_default='unmatched', index=True),
        sa.Column('matched_receipt_id', postgresql.UUID(as_uuid=True),
                  sa.ForeignKey('receipts.id', ondelete='SET NULL'), nullable=True),
        sa.Column('match_confidence', sa.Numeric(3, 2), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )


def downgrade():
    op.drop_table('bank_transactions')
    op.drop_table('bank_connections')
