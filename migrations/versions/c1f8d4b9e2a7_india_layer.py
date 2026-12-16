"""India: tax on receipts, what a business does, and its tax registration

Receipts carry the tax charged, the seller's tax registration and the invoice
number -- what GST input credit is claimed from. A business profile says what
the business does (which decides the presumptive scheme) and its own
registration.

Revision ID: c1f8d4b9e2a7
Revises: b9e4f7a2d6c1
Create Date: 2026-09-13
"""
from alembic import op
import sqlalchemy as sa

revision = 'c1f8d4b9e2a7'
down_revision = 'b9e4f7a2d6c1'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('receipts', sa.Column('tax_amount', sa.Numeric(10, 2), nullable=True))
    op.add_column('receipts', sa.Column('supplier_tax_id', sa.String(length=32), nullable=True))
    op.add_column('receipts', sa.Column('invoice_number', sa.String(length=64), nullable=True))
    op.add_column('business_profiles', sa.Column('nature', sa.String(length=20), nullable=True))
    op.add_column('business_profiles', sa.Column('tax_registration', sa.String(length=32), nullable=True))


def downgrade():
    op.drop_column('business_profiles', 'tax_registration')
    op.drop_column('business_profiles', 'nature')
    op.drop_column('receipts', 'invoice_number')
    op.drop_column('receipts', 'supplier_tax_id')
    op.drop_column('receipts', 'tax_amount')
