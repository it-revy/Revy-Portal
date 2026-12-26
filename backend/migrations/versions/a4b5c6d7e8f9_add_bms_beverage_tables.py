"""Add BMS Beverage Catalogue and Consumption Entries Tables

Revision ID: a4b5c6d7e8f9
Revises: z3a4b5c6d7e8
Create Date: 2026-11-21 16:30:00.000000

"""
import uuid
from datetime import datetime, timezone
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.engine.reflection import Inspector
from sqlalchemy.sql import table, column

# revision identifiers, used by Alembic.
revision: str = 'a4b5c6d7e8f9'
down_revision: Union[str, None] = 'z3a4b5c6d7e8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    is_sqlite = bind.dialect.name == "sqlite"
    tables = inspector.get_table_names()

    # 1. Ensure bms_beverages table exists and has all columns
    if 'bms_beverages' not in tables:
        op.create_table(
            'bms_beverages',
            sa.Column('id', sa.String(length=36), nullable=False),
            sa.Column('name', sa.String(length=100), nullable=False),
            sa.Column('description', sa.Text(), nullable=True),
            sa.Column('unit', sa.String(length=20), server_default='Cups', nullable=False),
            sa.Column('display_order', sa.Integer(), server_default='0', nullable=False),
            sa.Column('is_active', sa.Boolean(), server_default=sa.true(), nullable=False),
            sa.Column('created_at', sa.DateTime(), nullable=True),
            sa.Column('updated_at', sa.DateTime(), nullable=True),
            sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_bms_beverages_name'), 'bms_beverages', ['name'], unique=True)
    else:
        bev_cols = [c['name'] for c in inspector.get_columns('bms_beverages')]
        existing_bev_indexes = [ix['name'] for ix in inspector.get_indexes('bms_beverages')]

        if 'description' not in bev_cols:
            if is_sqlite:
                with op.batch_alter_table('bms_beverages') as batch_op:
                    batch_op.add_column(sa.Column('description', sa.Text(), nullable=True))
            else:
                op.add_column('bms_beverages', sa.Column('description', sa.Text(), nullable=True))

        if 'unit' not in bev_cols:
            if is_sqlite:
                with op.batch_alter_table('bms_beverages') as batch_op:
                    batch_op.add_column(sa.Column('unit', sa.String(length=20), server_default='Cups', nullable=False))
            else:
                op.add_column('bms_beverages', sa.Column('unit', sa.String(length=20), server_default='Cups', nullable=False))

        if 'display_order' not in bev_cols:
            if is_sqlite:
                with op.batch_alter_table('bms_beverages') as batch_op:
                    batch_op.add_column(sa.Column('display_order', sa.Integer(), server_default='0', nullable=False))
            else:
                op.add_column('bms_beverages', sa.Column('display_order', sa.Integer(), server_default='0', nullable=False))

        if 'is_active' not in bev_cols:
            if is_sqlite:
                with op.batch_alter_table('bms_beverages') as batch_op:
                    batch_op.add_column(sa.Column('is_active', sa.Boolean(), server_default=sa.true(), nullable=False))
            else:
                op.add_column('bms_beverages', sa.Column('is_active', sa.Boolean(), server_default=sa.true(), nullable=False))

        if 'ix_bms_beverages_name' not in existing_bev_indexes and 'name' in bev_cols:
            try:
                op.create_index(op.f('ix_bms_beverages_name'), 'bms_beverages', ['name'], unique=True)
            except Exception:
                pass

    # 2. Ensure bms_beverage_entries table exists and has all columns
    if 'bms_beverage_entries' not in tables:
        op.create_table(
            'bms_beverage_entries',
            sa.Column('id', sa.String(length=36), nullable=False),
            sa.Column('employee_id', sa.String(length=50), nullable=False),
            sa.Column('employee_name_snapshot', sa.String(length=150), nullable=False),
            sa.Column('beverage_id', sa.String(length=36), nullable=False),
            sa.Column('beverage_name_snapshot', sa.String(length=100), nullable=False),
            sa.Column('business_date', sa.String(length=10), nullable=False),
            sa.Column('session', sa.String(length=20), nullable=False),
            sa.Column('quantity', sa.Integer(), nullable=False),
            sa.Column('unit', sa.String(length=20), server_default='Cups', nullable=False),
            sa.Column('source', sa.String(length=30), server_default='EMPLOYEE', nullable=False),
            sa.Column('notes', sa.Text(), nullable=True),
            sa.Column('is_deleted', sa.Boolean(), server_default=sa.false(), nullable=False),
            sa.Column('deleted_at', sa.DateTime(), nullable=True),
            sa.Column('deleted_by', sa.String(length=150), nullable=True),
            sa.Column('deletion_reason', sa.Text(), nullable=True),
            sa.Column('created_by', sa.String(length=150), nullable=True),
            sa.Column('updated_by', sa.String(length=150), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=True),
            sa.Column('updated_at', sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(['beverage_id'], ['bms_beverages.id'], ondelete='RESTRICT'),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('employee_id', 'business_date', 'session', name='uq_bms_beverage_entries_emp_date_session')
        )
        op.create_index(op.f('ix_bms_beverage_entries_employee_id'), 'bms_beverage_entries', ['employee_id'], unique=False)
        op.create_index(op.f('ix_bms_beverage_entries_beverage_id'), 'bms_beverage_entries', ['beverage_id'], unique=False)
        op.create_index(op.f('ix_bms_beverage_entries_business_date'), 'bms_beverage_entries', ['business_date'], unique=False)
        op.create_index(op.f('ix_bms_beverage_entries_session'), 'bms_beverage_entries', ['session'], unique=False)
        op.create_index(op.f('ix_bms_beverage_entries_is_deleted'), 'bms_beverage_entries', ['is_deleted'], unique=False)
        op.create_index('ix_bms_beverage_entries_emp_date', 'bms_beverage_entries', ['employee_id', 'business_date'], unique=False)
        op.create_index('ix_bms_beverage_entries_date_session', 'bms_beverage_entries', ['business_date', 'session'], unique=False)
    else:
        ent_cols = [c['name'] for c in inspector.get_columns('bms_beverage_entries')]
        existing_ent_indexes = [ix['name'] for ix in inspector.get_indexes('bms_beverage_entries')]

        if 'source' not in ent_cols:
            if is_sqlite:
                with op.batch_alter_table('bms_beverage_entries') as batch_op:
                    batch_op.add_column(sa.Column('source', sa.String(length=30), server_default='EMPLOYEE', nullable=False))
            else:
                op.add_column('bms_beverage_entries', sa.Column('source', sa.String(length=30), server_default='EMPLOYEE', nullable=False))

        if 'created_by' not in ent_cols:
            if is_sqlite:
                with op.batch_alter_table('bms_beverage_entries') as batch_op:
                    batch_op.add_column(sa.Column('created_by', sa.String(length=150), nullable=True))
            else:
                op.add_column('bms_beverage_entries', sa.Column('created_by', sa.String(length=150), nullable=True))

        if 'updated_by' not in ent_cols:
            if is_sqlite:
                with op.batch_alter_table('bms_beverage_entries') as batch_op:
                    batch_op.add_column(sa.Column('updated_by', sa.String(length=150), nullable=True))
            else:
                op.add_column('bms_beverage_entries', sa.Column('updated_by', sa.String(length=150), nullable=True))

        if 'notes' not in ent_cols:
            if is_sqlite:
                with op.batch_alter_table('bms_beverage_entries') as batch_op:
                    batch_op.add_column(sa.Column('notes', sa.Text(), nullable=True))
            else:
                op.add_column('bms_beverage_entries', sa.Column('notes', sa.Text(), nullable=True))

        if 'unit' not in ent_cols:
            if is_sqlite:
                with op.batch_alter_table('bms_beverage_entries') as batch_op:
                    batch_op.add_column(sa.Column('unit', sa.String(length=20), server_default='Cups', nullable=False))
            else:
                op.add_column('bms_beverage_entries', sa.Column('unit', sa.String(length=20), server_default='Cups', nullable=False))

        # Check unique constraint
        ent_uqs = [uq['name'] for uq in inspector.get_unique_constraints('bms_beverage_entries')]
        if 'uq_bms_beverage_entries_emp_date_session' not in ent_uqs and not is_sqlite:
            try:
                op.create_unique_constraint(
                    'uq_bms_beverage_entries_emp_date_session',
                    'bms_beverage_entries',
                    ['employee_id', 'business_date', 'session']
                )
            except Exception:
                pass

        for ix_name, ix_cols in [
            ('ix_bms_beverage_entries_employee_id', ['employee_id']),
            ('ix_bms_beverage_entries_beverage_id', ['beverage_id']),
            ('ix_bms_beverage_entries_business_date', ['business_date']),
            ('ix_bms_beverage_entries_session', ['session']),
            ('ix_bms_beverage_entries_is_deleted', ['is_deleted']),
            ('ix_bms_beverage_entries_emp_date', ['employee_id', 'business_date']),
            ('ix_bms_beverage_entries_date_session', ['business_date', 'session']),
        ]:
            if ix_name not in existing_ent_indexes:
                try:
                    op.create_index(ix_name, 'bms_beverage_entries', ix_cols, unique=False)
                except Exception:
                    pass

    # 3. Idempotently Seed initial beverages: Tea, Green Tea, Coffee
    now = datetime.now(timezone.utc)
    existing_rows = bind.execute(sa.text("SELECT lower(name) FROM bms_beverages")).fetchall()
    existing_names = {r[0] for r in existing_rows}

    default_beverages = [
        {
            'name': 'Tea',
            'description': 'Traditional hot brewed tea',
            'unit': 'Cups',
            'display_order': 1,
            'is_active': True,
        },
        {
            'name': 'Green Tea',
            'description': 'Refreshing herbal green tea',
            'unit': 'Cups',
            'display_order': 2,
            'is_active': True,
        },
        {
            'name': 'Coffee',
            'description': 'Hot freshly brewed coffee',
            'unit': 'Cups',
            'display_order': 3,
            'is_active': True,
        }
    ]

    inserts = []
    for b in default_beverages:
        if b['name'].lower() not in existing_names:
            inserts.append({
                'id': str(uuid.uuid4()),
                'name': b['name'],
                'description': b['description'],
                'unit': b['unit'],
                'display_order': b['display_order'],
                'is_active': b['is_active'],
                'created_at': now,
                'updated_at': now
            })

    if inserts:
        beverages_table = table(
            'bms_beverages',
            column('id', sa.String),
            column('name', sa.String),
            column('description', sa.Text),
            column('unit', sa.String),
            column('display_order', sa.Integer),
            column('is_active', sa.Boolean),
            column('created_at', sa.DateTime),
            column('updated_at', sa.DateTime)
        )
        op.bulk_insert(beverages_table, inserts)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    tables = inspector.get_table_names()

    if 'bms_beverage_entries' in tables:
        op.drop_table('bms_beverage_entries')
    if 'bms_beverages' in tables:
        op.drop_table('bms_beverages')
