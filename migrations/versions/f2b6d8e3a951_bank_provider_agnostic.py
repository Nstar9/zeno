"""Make bank connections provider-agnostic

plaid_item_id and plaid_transaction_id put a vendor's name in the schema --
the same coupling receipts.image_url had when it stored a full S3 URL. Bank
connectivity is a jurisdiction layer: Plaid reaches the US, Canada, the UK and
much of Europe, India moves through the RBI Account Aggregator framework, and
statement upload covers everywhere else. Columns named after one of them
cannot express that.

Renamed rather than dropped and recreated, so existing connections keep
working. Existing rows are backfilled to 'plaid', which is what they are.

Revision ID: f2b6d8e3a951
Revises: e4a7c2f9b183
Create Date: 2026-09-04
"""
from alembic import op
import sqlalchemy as sa

revision = 'f2b6d8e3a951'
down_revision = 'e4a7c2f9b183'
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column('bank_connections', 'plaid_item_id', new_column_name='external_item_id')
    op.alter_column('bank_transactions', 'plaid_transaction_id',
                    new_column_name='external_transaction_id')

    # server_default backfills every existing row in one statement; the
    # application default takes over for new rows.
    op.add_column('bank_connections', sa.Column(
        'provider', sa.String(length=20), nullable=False, server_default='plaid'))
    op.add_column('bank_transactions', sa.Column(
        'provider', sa.String(length=20), nullable=False, server_default='plaid'))

    op.create_index('idx_bank_conn_provider', 'bank_connections', ['provider'])
    op.create_index('idx_bank_txn_provider', 'bank_transactions', ['provider'])


def downgrade():
    op.drop_index('idx_bank_txn_provider', table_name='bank_transactions')
    op.drop_index('idx_bank_conn_provider', table_name='bank_connections')
    op.drop_column('bank_transactions', 'provider')
    op.drop_column('bank_connections', 'provider')
    op.alter_column('bank_transactions', 'external_transaction_id',
                    new_column_name='plaid_transaction_id')
    op.alter_column('bank_connections', 'external_item_id', new_column_name='plaid_item_id')
