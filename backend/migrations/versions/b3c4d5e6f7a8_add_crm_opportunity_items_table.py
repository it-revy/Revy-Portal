"""Add independent crm_opportunity_items table

Revision ID: b3c4d5e6f7a8
Revises: a2b3c4d5e6f7
Create Date: 2026-12-12 14:05:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b3c4d5e6f7a8'
down_revision: Union[str, None] = 'a2b3c4d5e6f7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'crm_opportunity_items' not in tables:
        op.create_table(
            'crm_opportunity_items',
            sa.Column('id', sa.String(length=36), primary_key=True),
            sa.Column(
                'opportunity_id',
                sa.String(length=36),
                sa.ForeignKey('crm_opportunities.id', ondelete='CASCADE'),
                nullable=False,
            ),
            sa.Column(
                'service_id',
                sa.String(length=36),
                sa.ForeignKey('crm_services.id', ondelete='RESTRICT'),
                nullable=False,
            ),
            sa.Column('quantity', sa.Numeric(18, 4), nullable=False),
            sa.Column('description', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.Column(
                'created_by_id',
                sa.String(length=36),
                sa.ForeignKey('users.id', ondelete='SET NULL'),
                nullable=True,
            ),
            sa.Column(
                'updated_by_id',
                sa.String(length=36),
                sa.ForeignKey('users.id', ondelete='SET NULL'),
                nullable=True,
            ),
            sa.CheckConstraint('quantity > 0', name='ck_crm_opportunity_item_qty_pos'),
        )
        op.create_index('ix_crm_opportunity_items_opportunity_id', 'crm_opportunity_items', ['opportunity_id'], unique=False)
        op.create_index('ix_crm_opportunity_items_service_id', 'crm_opportunity_items', ['service_id'], unique=False)
    else:
        actual_cols = {c['name'] for c in inspector.get_columns('crm_opportunity_items')}
        expected_cols = {
            'id', 'opportunity_id', 'service_id', 'quantity', 'description',
            'created_at', 'updated_at', 'created_by_id', 'updated_by_id',
        }
        missing_cols = sorted(expected_cols - actual_cols)
        if missing_cols:
            raise RuntimeError(
                f"Migration b3c4d5e6f7a8 aborted: pre-existing 'crm_opportunity_items' "
                f"missing columns: {missing_cols}"
            )
        actual_indexes = {ix['name'] for ix in inspector.get_indexes('crm_opportunity_items')}
        missing_idx = sorted({'ix_crm_opportunity_items_opportunity_id', 'ix_crm_opportunity_items_service_id'} - actual_indexes)
        if missing_idx:
            raise RuntimeError(
                f"Migration b3c4d5e6f7a8 aborted: pre-existing 'crm_opportunity_items' "
                f"missing indexes: {missing_idx}"
            )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'crm_opportunity_items' in tables:
        op.drop_index('ix_crm_opportunity_items_service_id', table_name='crm_opportunity_items')
        op.drop_index('ix_crm_opportunity_items_opportunity_id', table_name='crm_opportunity_items')
        op.drop_table('crm_opportunity_items')
