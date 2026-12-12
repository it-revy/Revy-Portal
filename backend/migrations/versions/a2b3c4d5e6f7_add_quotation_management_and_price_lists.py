"""Add dedicated Quotation Management and Price List Master tables

Revision ID: a2b3c4d5e6f7
Revises: z3a4b5c6d7e8
Create Date: 2026-12-12 11:15:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.engine.reflection import Inspector


# revision identifiers, used by Alembic.
revision: str = 'a2b3c4d5e6f7'
down_revision: Union[str, None] = 'z3a4b5c6d7e8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    tables = inspector.get_table_names()

    if 'crm_price_lists' not in tables:
        op.create_table(
            'crm_price_lists',
            sa.Column('id', sa.String(length=36), primary_key=True),
            sa.Column('name', sa.String(length=255), nullable=False),
            sa.Column('currency', sa.String(length=10), nullable=False, server_default='INR'),
            sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
            sa.Column('created_by_id', sa.String(length=36), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
            sa.Column('updated_by_id', sa.String(length=36), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
        )
        op.create_index('ix_crm_price_lists_name', 'crm_price_lists', ['name'], unique=True)
        op.create_index('ix_crm_price_lists_is_active', 'crm_price_lists', ['is_active'], unique=False)

    if 'crm_price_list_items' not in tables:
        op.create_table(
            'crm_price_list_items',
            sa.Column('id', sa.String(length=36), primary_key=True),
            sa.Column('price_list_id', sa.String(length=36), sa.ForeignKey('crm_price_lists.id', ondelete='CASCADE'), nullable=False),
            sa.Column('service_id', sa.String(length=36), sa.ForeignKey('crm_services.id', ondelete='RESTRICT'), nullable=False),
            sa.Column('rate', sa.Numeric(18, 4), nullable=False, server_default='0'),
            sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.text('true')),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.UniqueConstraint('price_list_id', 'service_id', name='uq_crm_price_list_service'),
            sa.CheckConstraint('rate >= 0', name='ck_crm_price_list_item_rate_non_neg'),
        )
        op.create_index('ix_crm_price_list_items_price_list_id', 'crm_price_list_items', ['price_list_id'], unique=False)
        op.create_index('ix_crm_price_list_items_service_id', 'crm_price_list_items', ['service_id'], unique=False)

    if 'crm_quotations' not in tables:
        op.create_table(
            'crm_quotations',
            sa.Column('id', sa.String(length=36), primary_key=True),
            sa.Column('quotation_id', sa.String(length=50), nullable=False),
            sa.Column('opportunity_id', sa.String(length=36), sa.ForeignKey('crm_opportunities.id', ondelete='RESTRICT'), nullable=False),
            sa.Column('account_id', sa.String(length=36), sa.ForeignKey('accounts.id', ondelete='SET NULL'), nullable=True),
            sa.Column('price_list_id', sa.String(length=36), sa.ForeignKey('crm_price_lists.id', ondelete='RESTRICT'), nullable=True),
            sa.Column('currency', sa.String(length=10), nullable=False, server_default='INR'),
            sa.Column('title', sa.String(length=255), nullable=True),
            sa.Column('notes', sa.Text(), nullable=True),
            sa.Column('total_amount', sa.Numeric(18, 2), nullable=False, server_default='0'),
            sa.Column('created_by_id', sa.String(length=36), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
            sa.Column('updated_by_id', sa.String(length=36), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.CheckConstraint('total_amount >= 0', name='ck_crm_quotation_total_non_neg'),
        )
        op.create_index('ix_crm_quotations_quotation_id', 'crm_quotations', ['quotation_id'], unique=True)
        op.create_index('ix_crm_quotations_opportunity_id', 'crm_quotations', ['opportunity_id'], unique=False)
        op.create_index('ix_crm_quotations_account_id', 'crm_quotations', ['account_id'], unique=False)
        op.create_index('ix_crm_quotations_price_list_id', 'crm_quotations', ['price_list_id'], unique=False)
        op.create_index('ix_crm_quotations_created_at', 'crm_quotations', ['created_at'], unique=False)

    if 'crm_quotation_items' not in tables:
        op.create_table(
            'crm_quotation_items',
            sa.Column('id', sa.String(length=36), primary_key=True),
            sa.Column('quotation_id', sa.String(length=36), sa.ForeignKey('crm_quotations.id', ondelete='CASCADE'), nullable=False),
            sa.Column('service_id', sa.String(length=36), sa.ForeignKey('crm_services.id', ondelete='RESTRICT'), nullable=False),
            sa.Column('service_name', sa.String(length=255), nullable=False),
            sa.Column('description', sa.Text(), nullable=True),
            sa.Column('quantity', sa.Numeric(18, 4), nullable=False, server_default='1'),
            sa.Column('rate', sa.Numeric(18, 4), nullable=False, server_default='0'),
            sa.Column('total_amount', sa.Numeric(18, 2), nullable=False, server_default='0'),
            sa.Column('sort_order', sa.Integer(), nullable=False, server_default='0'),
            sa.Column('created_at', sa.DateTime(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), nullable=False),
            sa.CheckConstraint('quantity > 0', name='ck_crm_quotation_item_qty_pos'),
            sa.CheckConstraint('rate >= 0', name='ck_crm_quotation_item_rate_non_neg'),
            sa.CheckConstraint('total_amount >= 0', name='ck_crm_quotation_item_total_non_neg'),
        )
        op.create_index('ix_crm_quotation_items_quotation_id', 'crm_quotation_items', ['quotation_id'], unique=False)
        op.create_index('ix_crm_quotation_items_service_id', 'crm_quotation_items', ['service_id'], unique=False)


def downgrade() -> None:
    op.drop_table('crm_quotation_items')
    op.drop_table('crm_quotations')
    op.drop_table('crm_price_list_items')
    op.drop_table('crm_price_lists')
