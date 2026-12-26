"""Add MIS (Management Information System) module tables

Revision ID: a4b5c6d7e8f0
Revises: z3a4b5c6d7e8
Create Date: 2026-12-18 12:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.engine.reflection import Inspector


# revision identifiers, used by Alembic.
revision: str = 'a4b5c6d7e8f0'
down_revision: Union[str, None] = 'z3a4b5c6d7e8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    tables = set(inspector.get_table_names())

    if 'mis_user_profiles' not in tables:
        op.create_table(
            'mis_user_profiles',
            sa.Column('id', sa.String(length=36), nullable=False),
            sa.Column('user_id', sa.String(length=36), nullable=False),
            sa.Column('department_id', sa.String(length=36), nullable=False),
            sa.Column('is_active', sa.Boolean(), server_default='true', nullable=False),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
            sa.ForeignKeyConstraint(['department_id'], ['departments.id'], ondelete='RESTRICT'),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('user_id')
        )
        op.create_index('ix_mis_user_profiles_user_id', 'mis_user_profiles', ['user_id'], unique=True)
        op.create_index('ix_mis_user_profiles_department_id', 'mis_user_profiles', ['department_id'], unique=False)

    if 'mis_records' not in tables:
        op.create_table(
            'mis_records',
            sa.Column('id', sa.String(length=36), nullable=False),
            sa.Column('mis_code', sa.String(length=50), nullable=False),
            sa.Column('user_id', sa.String(length=36), nullable=False),
            sa.Column('department_id', sa.String(length=36), nullable=False),
            sa.Column('mis_date', sa.String(length=10), nullable=False),
            sa.Column('workflow_status', sa.String(length=50), server_default='Draft', nullable=False),
            sa.Column('reopen_scope', sa.String(length=30), nullable=True),
            sa.Column('reopen_reason', sa.Text(), nullable=True),
            sa.Column('reopened_by_id', sa.String(length=36), nullable=True),
            sa.Column('reopened_at', sa.DateTime(), nullable=True),
            sa.Column('submitted_at', sa.DateTime(), nullable=True),
            sa.Column('resubmitted_at', sa.DateTime(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
            sa.ForeignKeyConstraint(['department_id'], ['departments.id'], ondelete='RESTRICT'),
            sa.ForeignKeyConstraint(['reopened_by_id'], ['users.id'], ondelete='SET NULL'),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('user_id', 'mis_date', name='uq_mis_record_user_date')
        )
        op.create_index('ix_mis_records_mis_code', 'mis_records', ['mis_code'], unique=True)
        op.create_index('ix_mis_records_user_id', 'mis_records', ['user_id'], unique=False)
        op.create_index('ix_mis_records_department_id', 'mis_records', ['department_id'], unique=False)
        op.create_index('ix_mis_records_mis_date', 'mis_records', ['mis_date'], unique=False)
        op.create_index('ix_mis_records_workflow_status', 'mis_records', ['workflow_status'], unique=False)
        op.create_index('ix_mis_record_dept_date', 'mis_records', ['department_id', 'mis_date'], unique=False)

    if 'mis_activities' not in tables:
        op.create_table(
            'mis_activities',
            sa.Column('id', sa.String(length=36), nullable=False),
            sa.Column('mis_record_id', sa.String(length=36), nullable=False),
            sa.Column('sort_order', sa.Integer(), server_default='1', nullable=False),
            sa.Column('planned_activity', sa.Text(), nullable=False),
            sa.Column('activity_status', sa.String(length=30), server_default='Pending', nullable=False),
            sa.Column('remarks', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(['mis_record_id'], ['mis_records.id'], ondelete='CASCADE'),
            sa.PrimaryKeyConstraint('id')
        )
        op.create_index('ix_mis_activities_mis_record_id', 'mis_activities', ['mis_record_id'], unique=False)

    if 'mis_history' not in tables:
        op.create_table(
            'mis_history',
            sa.Column('id', sa.String(length=36), nullable=False),
            sa.Column('mis_record_id', sa.String(length=36), nullable=False),
            sa.Column('activity_id', sa.String(length=36), nullable=True),
            sa.Column('owner_user_id', sa.String(length=36), nullable=False),
            sa.Column('changed_by_id', sa.String(length=36), nullable=True),
            sa.Column('action', sa.String(length=50), nullable=False),
            sa.Column('field_name', sa.String(length=100), nullable=True),
            sa.Column('previous_value', sa.Text(), nullable=True),
            sa.Column('new_value', sa.Text(), nullable=True),
            sa.Column('details', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('expires_at', sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(['mis_record_id'], ['mis_records.id'], ondelete='CASCADE'),
            sa.ForeignKeyConstraint(['owner_user_id'], ['users.id'], ondelete='CASCADE'),
            sa.ForeignKeyConstraint(['changed_by_id'], ['users.id'], ondelete='SET NULL'),
            sa.PrimaryKeyConstraint('id')
        )
        op.create_index('ix_mis_history_mis_record_id', 'mis_history', ['mis_record_id'], unique=False)
        op.create_index('ix_mis_history_owner_user_id', 'mis_history', ['owner_user_id'], unique=False)
        op.create_index('ix_mis_history_changed_by_id', 'mis_history', ['changed_by_id'], unique=False)
        op.create_index('ix_mis_history_action', 'mis_history', ['action'], unique=False)
        op.create_index('ix_mis_history_created_at', 'mis_history', ['created_at'], unique=False)
        op.create_index('ix_mis_history_expires_at', 'mis_history', ['expires_at'], unique=False)

    if 'mis_absences' not in tables:
        op.create_table(
            'mis_absences',
            sa.Column('id', sa.String(length=36), nullable=False),
            sa.Column('user_id', sa.String(length=36), nullable=False),
            sa.Column('department_id', sa.String(length=36), nullable=False),
            sa.Column('absence_date', sa.String(length=10), nullable=False),
            sa.Column('reason', sa.Text(), nullable=False),
            sa.Column('pre_approved', sa.Boolean(), server_default='false', nullable=False),
            sa.Column('marked_by_id', sa.String(length=36), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
            sa.ForeignKeyConstraint(['department_id'], ['departments.id'], ondelete='RESTRICT'),
            sa.ForeignKeyConstraint(['marked_by_id'], ['users.id'], ondelete='SET NULL'),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('user_id', 'absence_date', name='uq_mis_absence_user_date')
        )
        op.create_index('ix_mis_absences_user_id', 'mis_absences', ['user_id'], unique=False)
        op.create_index('ix_mis_absences_department_id', 'mis_absences', ['department_id'], unique=False)
        op.create_index('ix_mis_absences_absence_date', 'mis_absences', ['absence_date'], unique=False)
        op.create_index('ix_mis_absence_dept_date', 'mis_absences', ['department_id', 'absence_date'], unique=False)


def downgrade() -> None:
    op.drop_table('mis_absences')
    op.drop_table('mis_history')
    op.drop_table('mis_activities')
    op.drop_table('mis_records')
    op.drop_table('mis_user_profiles')
