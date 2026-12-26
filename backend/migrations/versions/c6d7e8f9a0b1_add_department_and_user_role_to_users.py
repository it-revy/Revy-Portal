"""Add department and user_role to users

Revision ID: c6d7e8f9a0b1
Revises: b5c6d7e8f9a0
Create Date: 2026-12-25 16:45:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.engine.reflection import Inspector


revision: str = 'c6d7e8f9a0b1'
down_revision: Union[str, None] = 'b5c6d7e8f9a0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    tables = set(inspector.get_table_names())
    if 'users' in tables:
        cols = [c['name'] for c in inspector.get_columns('users')]
        if 'department' not in cols:
            op.add_column('users', sa.Column('department', sa.String(length=100), nullable=True))
        if 'user_role' not in cols:
            op.add_column('users', sa.Column('user_role', sa.String(length=50), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    tables = set(inspector.get_table_names())
    if 'users' in tables:
        cols = [c['name'] for c in inspector.get_columns('users')]
        if 'user_role' in cols:
            op.drop_column('users', 'user_role')
        if 'department' in cols:
            op.drop_column('users', 'department')
