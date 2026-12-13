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


def _verify_existing_table(
    inspector,
    table_name: str,
    expected_cols: set[str],
    expected_indexes: set[str],
) -> None:
    actual_cols = {c['name'] for c in inspector.get_columns(table_name)}
    missing_cols = sorted(expected_cols - actual_cols)
    if missing_cols:
        raise RuntimeError(
            f"Migration a2b3c4d5e6f7 aborted: pre-existing table '{table_name}' "
            f"is missing required columns: {missing_cols}"
        )
    actual_indexes = {ix['name'] for ix in inspector.get_indexes(table_name)}
    missing_indexes = sorted(expected_indexes - actual_indexes)
    if missing_indexes:
        raise RuntimeError(
            f"Migration a2b3c4d5e6f7 aborted: pre-existing table '{table_name}' "
            f"is missing required indexes: {missing_indexes}"
        )


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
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
    else:
        _verify_existing_table(
            inspector,
            'crm_price_lists',
            {'id', 'name', 'currency', 'is_active', 'created_by_id', 'updated_by_id', 'created_at', 'updated_at'},
            {'ix_crm_price_lists_name', 'ix_crm_price_lists_is_active'},
        )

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
    else:
        _verify_existing_table(
            inspector,
            'crm_price_list_items',
            {'id', 'price_list_id', 'service_id', 'rate', 'is_active', 'created_at', 'updated_at'},
            {'ix_crm_price_list_items_price_list_id', 'ix_crm_price_list_items_service_id'},
        )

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
    else:
        _verify_existing_table(
            inspector,
            'crm_quotations',
            {
                'id', 'quotation_id', 'opportunity_id', 'account_id', 'price_list_id',
                'currency', 'title', 'notes', 'total_amount', 'created_by_id',
                'updated_by_id', 'created_at', 'updated_at',
            },
            {
                'ix_crm_quotations_quotation_id', 'ix_crm_quotations_opportunity_id',
                'ix_crm_quotations_account_id', 'ix_crm_quotations_price_list_id',
                'ix_crm_quotations_created_at',
            },
        )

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
    else:
        _verify_existing_table(
            inspector,
            'crm_quotation_items',
            {
                'id', 'quotation_id', 'service_id', 'service_name', 'description',
                'quantity', 'rate', 'total_amount', 'sort_order', 'created_at', 'updated_at',
            },
            {'ix_crm_quotation_items_quotation_id', 'ix_crm_quotation_items_service_id'},
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    for tbl in ('crm_quotation_items', 'crm_quotations', 'crm_price_list_items', 'crm_price_lists'):
        if tbl in tables:
            op.drop_table(tbl)
