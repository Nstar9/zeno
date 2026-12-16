"""Make users.password_hash nullable for OAuth users

Google/Microsoft sign-ups have no password. The User model already declares
password_hash as nullable; this brings the database in line so OAuth user
creation doesn't depend on the random-password workaround in routes/auth.py.

Revision ID: b7d3e9a1c4f2
Revises: 8efb18277b61
Create Date: 2026-07-14 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b7d3e9a1c4f2'
down_revision = '8efb18277b61'
branch_labels = None
depends_on = None


def upgrade():
    op.alter_column(
        'users',
        'password_hash',
        existing_type=sa.String(length=255),
        nullable=True,
    )


def downgrade():
    # Rows with NULL password_hash (OAuth users) would violate NOT NULL;
    # backfill is intentionally not attempted — downgrade only works if
    # no OAuth users exist.
    op.alter_column(
        'users',
        'password_hash',
        existing_type=sa.String(length=255),
        nullable=False,
    )
