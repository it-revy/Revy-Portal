"""Time-based Price Lists, Opportunity price_list_id, and OpportunityItem pricing

Revision ID: c0d1e2f3a4b5
Revises: b9c0d1e2f3a4
Create Date: 2026-12-19 15:10:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = 'c0d1e2f3a4b5'
down_revision: Union[str, None] = 'b9c0d1e2f3a4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'crm_price_lists' in tables:
        pl_cols = {c['name'] for c in inspector.get_columns('crm_price_lists')}
        if 'price_list_id' not in pl_cols:
            op.add_column('crm_price_lists', sa.Column('price_list_id', sa.String(length=50), nullable=True))
            op.create_index('ix_crm_price_lists_price_list_id', 'crm_price_lists', ['price_list_id'], unique=True)
        if 'start_date' not in pl_cols:
            op.add_column('crm_price_lists', sa.Column('start_date', sa.Date(), nullable=True))
            op.create_index('ix_crm_price_lists_start_date', 'crm_price_lists', ['start_date'], unique=False)
        if 'end_date' not in pl_cols:
            op.add_column('crm_price_lists', sa.Column('end_date', sa.Date(), nullable=True))
            op.create_index('ix_crm_price_lists_end_date', 'crm_price_lists', ['end_date'], unique=False)
        if 'currency_id' not in pl_cols:
            if bind.dialect.name == 'sqlite':
                with op.batch_alter_table('crm_price_lists') as batch_op:
                    batch_op.add_column(sa.Column('currency_id', sa.String(length=36), nullable=True))
            else:
                op.add_column(
                    'crm_price_lists',
                    sa.Column('currency_id', sa.String(length=36), sa.ForeignKey('crm_currencies.id', ondelete='RESTRICT'), nullable=True),
                )
            op.create_index('ix_crm_price_lists_currency_id', 'crm_price_lists', ['currency_id'], unique=False)

    if 'crm_price_list_items' in tables:
        pli_cols = {c['name'] for c in inspector.get_columns('crm_price_list_items')}
        if 'description' not in pli_cols:
            op.add_column('crm_price_list_items', sa.Column('description', sa.Text(), nullable=True))

    if 'crm_opportunities' in tables:
        opp_cols = {c['name'] for c in inspector.get_columns('crm_opportunities')}
        if 'price_list_id' not in opp_cols:
            if bind.dialect.name == 'sqlite':
                with op.batch_alter_table('crm_opportunities') as batch_op:
                    batch_op.add_column(sa.Column('price_list_id', sa.String(length=36), nullable=True))
            else:
                op.add_column(
                    'crm_opportunities',
                    sa.Column('price_list_id', sa.String(length=36), sa.ForeignKey('crm_price_lists.id', ondelete='SET NULL'), nullable=True),
                )
            op.create_index('ix_crm_opportunities_price_list_id', 'crm_opportunities', ['price_list_id'], unique=False)

    if 'crm_opportunity_items' in tables:
        oi_cols = {c['name'] for c in inspector.get_columns('crm_opportunity_items')}
        if 'unit_price' not in oi_cols:
            op.add_column('crm_opportunity_items', sa.Column('unit_price', sa.Numeric(18, 4), nullable=False, server_default='0.0'))
        if 'total_price' not in oi_cols:
            op.add_column('crm_opportunity_items', sa.Column('total_price', sa.Numeric(18, 2), nullable=False, server_default='0.0'))
        if 'currency' not in oi_cols:
            op.add_column('crm_opportunity_items', sa.Column('currency', sa.String(length=10), nullable=False, server_default='INR'))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'crm_opportunity_items' in tables:
        oi_cols = {c['name'] for c in inspector.get_columns('crm_opportunity_items')}
        for col in ('currency', 'total_price', 'unit_price'):
            if col in oi_cols:
                op.drop_column('crm_opportunity_items', col)

    if 'crm_opportunities' in tables:
        opp_cols = {c['name'] for c in inspector.get_columns('crm_opportunities')}
        if 'price_list_id' in opp_cols:
            op.drop_index('ix_crm_opportunities_price_list_id', table_name='crm_opportunities')
            op.drop_column('crm_opportunities', 'price_list_id')

    if 'crm_price_list_items' in tables:
        pli_cols = {c['name'] for c in inspector.get_columns('crm_price_list_items')}
        if 'description' in pli_cols:
            op.drop_column('crm_price_list_items', 'description')

    if 'crm_price_lists' in tables:
        pl_cols = {c['name'] for c in inspector.get_columns('crm_price_lists')}
        for idx, col in (
            ('ix_crm_price_lists_currency_id', 'currency_id'),
            ('ix_crm_price_lists_end_date', 'end_date'),
            ('ix_crm_price_lists_start_date', 'start_date'),
            ('ix_crm_price_lists_price_list_id', 'price_list_id'),
        ):
            if col in pl_cols:
                op.drop_index(idx, table_name='crm_price_lists')
                op.drop_column('crm_price_lists', col)
