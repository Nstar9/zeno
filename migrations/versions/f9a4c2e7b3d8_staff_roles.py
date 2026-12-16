"""Reviewers: staff roles and which customers each reviewer may see

Until now, "reviewer" meant a founder email. Before anyone else reviews books,
a reviewer is a granted role, and sees only the customers assigned to them.
Partial unique indexes keep one live grant and one live assignment at a time,
with ended ones kept as history.

Revision ID: f9a4c2e7b3d8
Revises: e8f3b1c5a7d2
Create Date: 2026-09-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision = 'f9a4c2e7b3d8'
down_revision = 'e8f3b1c5a7d2'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'staff_roles',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('role', sa.String(length=20), nullable=False),
        sa.Column('reason', sa.Text(), nullable=False),
        sa.Column('granted_by', sa.String(length=64), nullable=False),
        sa.Column('granted_at', sa.DateTime(), nullable=False),
        sa.Column('revoked_at', sa.DateTime(), nullable=True),
        sa.Column('revoked_by', sa.String(length=64), nullable=True),
        sa.Column('revoke_reason', sa.Text(), nullable=True),
    )
    op.create_index('ix_staff_roles_user_id', 'staff_roles', ['user_id'])
    op.create_index('uq_staff_roles_active', 'staff_roles', ['user_id', 'role'], unique=True,
                    postgresql_where=sa.text('revoked_at IS NULL'))

    op.create_table(
        'reviewer_assignments',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('reviewer_id', UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('customer_id', UUID(as_uuid=True),
                  sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('assigned_by', sa.String(length=64), nullable=False),
        sa.Column('assigned_at', sa.DateTime(), nullable=False),
        sa.Column('ended_at', sa.DateTime(), nullable=True),
        sa.Column('ended_by', sa.String(length=64), nullable=True),
        sa.Column('end_reason', sa.Text(), nullable=True),
    )
    op.create_index('ix_reviewer_assignments_reviewer_id', 'reviewer_assignments', ['reviewer_id'])
    op.create_index('ix_reviewer_assignments_customer_id', 'reviewer_assignments', ['customer_id'])
    op.create_index('uq_reviewer_assignments_active', 'reviewer_assignments',
                    ['reviewer_id', 'customer_id'], unique=True,
                    postgresql_where=sa.text('ended_at IS NULL'))


def downgrade():
    op.drop_index('uq_reviewer_assignments_active', table_name='reviewer_assignments')
    op.drop_index('ix_reviewer_assignments_customer_id', table_name='reviewer_assignments')
    op.drop_index('ix_reviewer_assignments_reviewer_id', table_name='reviewer_assignments')
    op.drop_table('reviewer_assignments')
    op.drop_index('uq_staff_roles_active', table_name='staff_roles')
    op.drop_index('ix_staff_roles_user_id', table_name='staff_roles')
    op.drop_table('staff_roles')
