"""Add processing status to receipts (async evidence pipeline)

Extraction moves out of the HTTP request and into Cloud Tasks
(docs/ARCHITECTURE.md §2), so a receipt now has a state: it exists before it
has been read.

Existing rows default to 'manual', which is correct for them -- anything
already in the table was either entered by hand or extracted synchronously,
and in both cases there is no pending work.

Revision ID: b8e2d4f6c319
Revises: a7f1c3e5b208
Create Date: 2026-09-02
"""
from alembic import op
import sqlalchemy as sa

revision = 'b8e2d4f6c319'
down_revision = 'a7f1c3e5b208'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        'receipts',
        sa.Column(
            'processing_status',
            sa.String(length=20),
            nullable=False,
            server_default='manual',
        ),
    )
    op.add_column('receipts', sa.Column('processing_error', sa.Text(), nullable=True))
    op.add_column('receipts', sa.Column('processed_at', sa.DateTime(), nullable=True))

    # The sweep for stuck work ("everything pending for over an hour") and the
    # customer's own "still reading" view both filter on this.
    op.create_index(
        'idx_receipt_processing_status', 'receipts', ['processing_status']
    )


def downgrade():
    op.drop_index('idx_receipt_processing_status', table_name='receipts')
    op.drop_column('receipts', 'processed_at')
    op.drop_column('receipts', 'processing_error')
    op.drop_column('receipts', 'processing_status')
