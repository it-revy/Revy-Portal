"""Enforce integer quantity >= 1 on crm_opportunity_items

Revision ID: c4d5e6f7a8b9
Revises: b3c4d5e6f7a8
Create Date: 2026-12-12 14:15:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c4d5e6f7a8b9'
down_revision: Union[str, None] = 'b3c4d5e6f7a8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if 'crm_opportunity_items' not in inspector.get_table_names():
        return

    is_sqlite = bind.dialect.name == 'sqlite'
    if is_sqlite:
        op.execute("UPDATE crm_opportunity_items SET quantity = MAX(1, CAST(ROUND(quantity) AS INTEGER))")
        with op.batch_alter_table('crm_opportunity_items') as batch_op:
            batch_op.alter_column(
                'quantity',
                existing_type=sa.Numeric(18, 4),
                type_=sa.Integer(),
                nullable=False,
            )
    else:
        op.execute("UPDATE crm_opportunity_items SET quantity = GREATEST(1, ROUND(quantity))")
        op.execute("ALTER TABLE crm_opportunity_items DROP CONSTRAINT IF EXISTS ck_crm_opportunity_item_qty_pos")
        op.alter_column(
            'crm_opportunity_items',
            'quantity',
            existing_type=sa.Numeric(18, 4),
            type_=sa.Integer(),
            nullable=False,
            postgresql_using='ROUND(quantity)::integer',
        )
        op.create_check_constraint(
            'ck_crm_opportunity_item_qty_pos',
            'crm_opportunity_items',
            'quantity >= 1',
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if 'crm_opportunity_items' not in inspector.get_table_names():
        return

    is_sqlite = bind.dialect.name == 'sqlite'
    if is_sqlite:
        with op.batch_alter_table('crm_opportunity_items') as batch_op:
            batch_op.alter_column(
                'quantity',
                existing_type=sa.Integer(),
                type_=sa.Numeric(18, 4),
                nullable=False,
            )
    else:
        op.execute("ALTER TABLE crm_opportunity_items DROP CONSTRAINT IF EXISTS ck_crm_opportunity_item_qty_pos")
        op.alter_column(
            'crm_opportunity_items',
            'quantity',
            existing_type=sa.Integer(),
            type_=sa.Numeric(18, 4),
            nullable=False,
        )
        op.create_check_constraint(
            'ck_crm_opportunity_item_qty_pos',
            'crm_opportunity_items',
            'quantity > 0',
        )
