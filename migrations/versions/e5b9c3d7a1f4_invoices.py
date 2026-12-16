"""Invoices: customers, invoices with GST, payments matched to deposits

Revision ID: e5b9c3d7a1f4
Revises: d2a7e5c9f4b8
Create Date: 2026-09-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = 'e5b9c3d7a1f4'
down_revision = 'd2a7e5c9f4b8'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('business_profiles', sa.Column('business_name', sa.String(length=255), nullable=True))
    op.add_column('business_profiles', sa.Column('address', sa.Text(), nullable=True))
    op.add_column('business_profiles', sa.Column('state_code', sa.String(length=2), nullable=True))
    op.add_column('business_profiles', sa.Column('upi_id', sa.String(length=100), nullable=True))
    op.add_column('bank_transactions', sa.Column('invoice_match_status', sa.String(length=10), nullable=True))

    op.create_table(
        'customers',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=True),
        sa.Column('phone', sa.String(length=32), nullable=True),
        sa.Column('tax_id', sa.String(length=32), nullable=True),
        sa.Column('country', sa.String(length=2), nullable=True),
        sa.Column('state_code', sa.String(length=2), nullable=True),
        sa.Column('address', sa.Text(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_customers_user_id', 'customers', ['user_id'])

    op.create_table(
        'invoices',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('customer_id', UUID(as_uuid=True), sa.ForeignKey('customers.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False),
        sa.Column('number', sa.String(length=40), nullable=True),
        sa.Column('series_year', sa.Integer(), nullable=True),
        sa.Column('sequence', sa.Integer(), nullable=True),
        sa.Column('issue_date', sa.Date(), nullable=False),
        sa.Column('due_date', sa.Date(), nullable=False),
        sa.Column('currency', sa.String(length=3), nullable=False),
        sa.Column('place_of_supply', sa.String(length=2), nullable=True),
        sa.Column('supply_type', sa.String(length=6), nullable=False),
        sa.Column('subtotal', sa.Numeric(14, 2), nullable=False),
        sa.Column('tax_total', sa.Numeric(14, 2), nullable=False),
        sa.Column('total', sa.Numeric(14, 2), nullable=False),
        sa.Column('amount_paid', sa.Numeric(14, 2), nullable=False),
        sa.Column('tds_withheld', sa.Numeric(14, 2), nullable=False),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('token_hash', sa.String(length=64), nullable=True),
        sa.Column('issued_at', sa.DateTime(), nullable=True),
        sa.Column('paid_at', sa.DateTime(), nullable=True),
        sa.Column('voided_at', sa.DateTime(), nullable=True),
        sa.Column('void_reason', sa.String(length=255), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('user_id', 'number', name='uq_invoices_user_number'),
        sa.UniqueConstraint('token_hash', name='uq_invoices_token_hash'),
    )
    op.create_index('ix_invoices_user_id', 'invoices', ['user_id'])
    op.create_index('ix_invoices_customer_id', 'invoices', ['customer_id'])
    op.create_index('ix_invoices_status', 'invoices', ['status'])
    op.create_index('ix_invoices_user_status', 'invoices', ['user_id', 'status'])
    op.create_index('ix_invoices_user_series', 'invoices', ['user_id', 'series_year', 'sequence'])

    op.create_table(
        'invoice_lines',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('invoice_id', UUID(as_uuid=True), sa.ForeignKey('invoices.id', ondelete='CASCADE'), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('description', sa.String(length=500), nullable=False),
        sa.Column('hsn_sac', sa.String(length=8), nullable=True),
        sa.Column('quantity', sa.Numeric(12, 3), nullable=False),
        sa.Column('unit_price', sa.Numeric(14, 2), nullable=False),
        sa.Column('tax_rate', sa.Numeric(5, 2), nullable=False),
        sa.Column('taxable_value', sa.Numeric(14, 2), nullable=False),
        sa.Column('cgst', sa.Numeric(14, 2), nullable=False),
        sa.Column('sgst', sa.Numeric(14, 2), nullable=False),
        sa.Column('igst', sa.Numeric(14, 2), nullable=False),
        sa.Column('tax_amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('total', sa.Numeric(14, 2), nullable=False),
    )
    op.create_index('ix_invoice_lines_invoice_id', 'invoice_lines', ['invoice_id'])

    op.create_table(
        'invoice_payments',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('invoice_id', UUID(as_uuid=True), sa.ForeignKey('invoices.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('tds_withheld', sa.Numeric(14, 2), nullable=False),
        sa.Column('paid_on', sa.Date(), nullable=False),
        sa.Column('source', sa.String(length=10), nullable=False),
        sa.Column('confidence', sa.Numeric(3, 2), nullable=True),
        sa.Column('bank_transaction_id', UUID(as_uuid=True),
                  sa.ForeignKey('bank_transactions.id', ondelete='SET NULL'), nullable=True),
        sa.Column('note', sa.String(length=255), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('bank_transaction_id', name='uq_invoice_payments_bank_transaction'),
    )
    op.create_index('ix_invoice_payments_invoice_id', 'invoice_payments', ['invoice_id'])
    op.create_index('ix_invoice_payments_user_id', 'invoice_payments', ['user_id'])


def downgrade():
    op.drop_table('invoice_payments')
    op.drop_table('invoice_lines')
    op.drop_table('invoices')
    op.drop_table('customers')
    op.drop_column('bank_transactions', 'invoice_match_status')
    for column in ('upi_id', 'state_code', 'address', 'business_name'):
        op.drop_column('business_profiles', column)
