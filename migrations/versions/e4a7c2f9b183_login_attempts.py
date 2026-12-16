"""Track failed sign-ins so brute force can be throttled per account

An in-process rate limiter is bypassed by being routed to a different Cloud
Run instance, and Cloud Run runs several. Counting failures in the database
is what makes the limit actually hold.

Revision ID: e4a7c2f9b183
Revises: d1c8b5a2e746
Create Date: 2026-09-04
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = 'e4a7c2f9b183'
down_revision = 'd1c8b5a2e746'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'login_attempts',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('identifier', sa.String(length=255), nullable=False),
        sa.Column('kind', sa.String(length=20), nullable=False),
        sa.Column('attempted_at', sa.DateTime(), nullable=False),
    )
    # The only query this table serves: count recent attempts for one
    # identifier. A composite index makes it a range scan rather than a seq
    # scan, which matters precisely when we are under attack.
    op.create_index(
        'idx_login_attempt_lookup', 'login_attempts',
        ['identifier', 'kind', 'attempted_at'],
    )


def downgrade():
    op.drop_index('idx_login_attempt_lookup', table_name='login_attempts')
    op.drop_table('login_attempts')
