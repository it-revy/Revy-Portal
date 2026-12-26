"""Add status_remarks_submitted_at to mis_records

Revision ID: b5c6d7e8f9a0
Revises: a4b5c6d7e8f0
Create Date: 2026-12-21 15:50:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.engine.reflection import Inspector


revision: str = 'b5c6d7e8f9a0'
down_revision: Union[str, None] = 'a4b5c6d7e8f0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    tables = set(inspector.get_table_names())
    if 'mis_records' in tables:
        cols = [c['name'] for c in inspector.get_columns('mis_records')]
        if 'status_remarks_submitted_at' not in cols:
            op.add_column('mis_records', sa.Column('status_remarks_submitted_at', sa.DateTime(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    tables = set(inspector.get_table_names())
    if 'mis_records' in tables:
        cols = [c['name'] for c in inspector.get_columns('mis_records')]
        if 'status_remarks_submitted_at' in cols:
            op.drop_column('mis_records', 'status_remarks_submitted_at')
