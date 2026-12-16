"""Model calls and eval cases

model_calls records every language-model call with the tokens it used, so cost
per document is measured. eval_cases holds receipts people corrected or
confirmed, as labelled examples for the extraction eval.

Revision ID: e8f3b1c5a7d2
Revises: d7e2a9c4f6b1
Create Date: 2026-09-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = 'e8f3b1c5a7d2'
down_revision = 'd7e2a9c4f6b1'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'model_calls',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=True),
        sa.Column('purpose', sa.String(length=40), nullable=False),
        sa.Column('subject_type', sa.String(length=40), nullable=True),
        sa.Column('subject_id', UUID(as_uuid=True), nullable=True),
        sa.Column('model', sa.String(length=80), nullable=False),
        sa.Column('outcome', sa.String(length=20), nullable=False, server_default='ok'),
        sa.Column('input_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('output_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('latency_ms', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('error', sa.String(length=255), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_model_calls_user_id', 'model_calls', ['user_id'])
    op.create_index('ix_model_calls_purpose', 'model_calls', ['purpose'])
    op.create_index('ix_model_calls_subject_id', 'model_calls', ['subject_id'])
    op.create_index('ix_model_calls_created_at', 'model_calls', ['created_at'])

    op.create_table(
        'eval_cases',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('receipt_id', UUID(as_uuid=True),
                  sa.ForeignKey('receipts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('source', sa.String(length=20), nullable=False),
        sa.Column('expected', JSONB(), nullable=False),
        sa.Column('recorded_prediction', JSONB(), nullable=False),
        sa.Column('corrected_fields', JSONB(), nullable=False),
        sa.Column('model', sa.String(length=80), nullable=True),
        sa.Column('harvested_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('receipt_id', name='uq_eval_cases_receipt_id'),
    )
    op.create_index('ix_eval_cases_user_id', 'eval_cases', ['user_id'])


def downgrade():
    op.drop_index('ix_eval_cases_user_id', table_name='eval_cases')
    op.drop_table('eval_cases')
    op.drop_index('ix_model_calls_created_at', table_name='model_calls')
    op.drop_index('ix_model_calls_subject_id', table_name='model_calls')
    op.drop_index('ix_model_calls_purpose', table_name='model_calls')
    op.drop_index('ix_model_calls_user_id', table_name='model_calls')
    op.drop_table('model_calls')
