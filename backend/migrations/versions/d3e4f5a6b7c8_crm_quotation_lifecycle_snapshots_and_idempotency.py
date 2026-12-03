"""CRM quotation lifecycle, lineage, snapshots, and idempotency

Revision ID: d3e4f5a6b7c8
Revises: c2d3e4f5a6b7
Create Date: 2026-12-01 10:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.engine.reflection import Inspector


# revision identifiers, used by Alembic.
revision: str = 'd3e4f5a6b7c8'
down_revision: Union[str, None] = 'c2d3e4f5a6b7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    is_sqlite = bind.dialect.name == "sqlite"
    is_pg = bind.dialect.name == "postgresql"
    tables = inspector.get_table_names()

    if 'crm_opportunity_quotations' in tables:
        q_cols = [c['name'] for c in inspector.get_columns('crm_opportunity_quotations')]
        q_indexes = [ix['name'] for ix in inspector.get_indexes('crm_opportunity_quotations')]
        q_uniques = [uq['name'] for uq in inspector.get_unique_constraints('crm_opportunity_quotations')]
        q_checks = [ck['name'] for ck in inspector.get_check_constraints('crm_opportunity_quotations')] if hasattr(inspector, 'get_check_constraints') else []
        q_fks = [fk['name'] for fk in inspector.get_foreign_keys('crm_opportunity_quotations')]

        new_q_cols = [
            ('reference_name', sa.String(length=255), True, None),
            ('parent_version_id', sa.String(length=36), True, None),
            ('selected_address_type', sa.String(length=20), False, 'BILLING'),
            ('address_snapshot', sa.JSON(), True, None),
            ('kind_attention_title', sa.String(length=10), True, None),
            ('kind_attention_name', sa.String(length=255), True, None),
            ('activated_at', sa.DateTime(), True, None),
            ('activated_by_id', sa.String(length=36), True, None),
            ('deactivated_at', sa.DateTime(), True, None),
            ('deactivated_by_id', sa.String(length=36), True, None),
            ('deactivation_reason', sa.Text(), True, None),
            ('activation_idempotency_key', sa.String(length=100), True, None),
        ]

        for col_name, col_type, nullable, server_default in new_q_cols:
            if col_name not in q_cols:
                kwargs = {'nullable': nullable}
                if server_default is not None:
                    kwargs['server_default'] = server_default
                op.add_column('crm_opportunity_quotations', sa.Column(col_name, col_type, **kwargs))

        # Safe server defaults on existing quotation columns (P3-T03 / Architecture Sec. 1.5)
        if not is_sqlite:
            op.alter_column('crm_opportunity_quotations', 'is_active', server_default=sa.false(), existing_type=sa.Boolean(), existing_nullable=False)
            op.alter_column('crm_opportunity_quotations', 'status', server_default='Draft', existing_type=sa.String(length=50), existing_nullable=False)
            for num_col, prec in [
                ('amount', (12, 2)),
                ('subtotal', (14, 2)),
                ('cgst_amount', (14, 2)),
                ('sgst_amount', (14, 2)),
                ('igst_amount', (14, 2)),
                ('total_tax', (14, 2)),
                ('discount_amount', (14, 2)),
            ]:
                if num_col in q_cols:
                    op.alter_column(
                        'crm_opportunity_quotations',
                        num_col,
                        server_default='0.00',
                        existing_type=sa.Numeric(*prec),
                        existing_nullable=False,
                    )

            if 'fk_opp_quote_parent_ver' not in q_fks:
                op.create_foreign_key(
                    'fk_opp_quote_parent_ver',
                    'crm_opportunity_quotations',
                    'crm_opportunity_quotations',
                    ['parent_version_id'],
                    ['id'],
                    ondelete='SET NULL',
                )
            if 'fk_opp_quote_activated_by' not in q_fks:
                op.create_foreign_key(
                    'fk_opp_quote_activated_by',
                    'crm_opportunity_quotations',
                    'users',
                    ['activated_by_id'],
                    ['id'],
                    ondelete='SET NULL',
                )
            if 'fk_opp_quote_deactivated_by' not in q_fks:
                op.create_foreign_key(
                    'fk_opp_quote_deactivated_by',
                    'crm_opportunity_quotations',
                    'users',
                    ['deactivated_by_id'],
                    ['id'],
                    ondelete='SET NULL',
                )

        # Normalize pre-existing rows safely without altering historical totals
        bind.execute(
            sa.text(
                "UPDATE crm_opportunity_quotations "
                "SET reference_name = COALESCE(reference_name, title)"
            )
        )

        # Normalize statuses to ('Draft', 'Activated', 'Deactivated') & ensure <= 1 active per opportunity
        existing_quotes = bind.execute(
            sa.text(
                "SELECT id, opportunity_id, status, is_active, approved_at, updated_at, created_at "
                "FROM crm_opportunity_quotations "
                "ORDER BY opportunity_id, created_at DESC, id DESC"
            )
        ).fetchall()

        seen_active_opps = set()
        for q_id, opp_id, q_status, q_active, approved_at, updated_at, created_at in existing_quotes:
            st = (q_status or 'Draft').strip()
            if st in ('Activated', 'Accepted', 'Approved', 'Shared with Client', 'Active') and bool(q_active):
                if opp_id not in seen_active_opps:
                    seen_active_opps.add(opp_id)
                    bind.execute(
                        sa.text(
                            "UPDATE crm_opportunity_quotations "
                            "SET status = 'Activated', is_active = :active_true, "
                            "    activated_at = COALESCE(activated_at, approved_at, updated_at, created_at), "
                            "    deactivated_at = NULL, deactivated_by_id = NULL, deactivation_reason = NULL "
                            "WHERE id = :id"
                        ),
                        {"active_true": True, "id": q_id},
                    )
                else:
                    bind.execute(
                        sa.text(
                            "UPDATE crm_opportunity_quotations "
                            "SET status = 'Deactivated', is_active = :active_false, "
                            "    deactivated_at = COALESCE(deactivated_at, updated_at, created_at), "
                            "    deactivation_reason = COALESCE(deactivation_reason, 'Normalized legacy multiple active rows') "
                            "WHERE id = :id"
                        ),
                        {"active_false": False, "id": q_id},
                    )
            elif st in ('Deactivated', 'Superseded', 'Rejected', 'Cancelled') or (st != 'Draft' and not bool(q_active)):
                bind.execute(
                    sa.text(
                        "UPDATE crm_opportunity_quotations "
                        "SET status = 'Deactivated', is_active = :active_false, "
                        "    deactivated_at = COALESCE(deactivated_at, updated_at, created_at) "
                        "WHERE id = :id"
                    ),
                    {"active_false": False, "id": q_id},
                )
            else:
                bind.execute(
                    sa.text(
                        "UPDATE crm_opportunity_quotations "
                        "SET status = 'Draft', is_active = :active_false, "
                        "    activated_at = NULL, activated_by_id = NULL, activation_idempotency_key = NULL, "
                        "    deactivated_at = NULL, deactivated_by_id = NULL, deactivation_reason = NULL "
                        "WHERE id = :id"
                    ),
                    {"active_false": False, "id": q_id},
                )

        # Constraints & indexes
        checks_to_add = [
            ('ck_opp_quote_addr_type', "selected_address_type IN ('BILLING', 'SHIPPING')"),
            ('ck_opp_quote_kind_attn_title', "kind_attention_title IS NULL OR kind_attention_title IN ('Dr.', 'Mr.', 'Mrs.', 'Miss.')"),
            ('ck_opp_quote_status_valid', "status IN ('Draft', 'Activated', 'Deactivated')"),
            ('ck_opp_quote_active_consistency', "(status = 'Activated' AND is_active = true) OR (status <> 'Activated' AND is_active = false)"),
            (
                'ck_opp_quote_draft_lifecycle_clean',
                "status <> 'Draft' OR ("
                "is_active = false AND activated_at IS NULL AND activated_by_id IS NULL "
                "AND activation_idempotency_key IS NULL AND deactivated_at IS NULL "
                "AND deactivated_by_id IS NULL AND deactivation_reason IS NULL"
                ")",
            ),
        ]

        if is_sqlite:
            with op.batch_alter_table('crm_opportunity_quotations') as batch_op:
                for ck_name, ck_sql in checks_to_add:
                    if ck_name not in q_checks:
                        batch_op.create_check_constraint(ck_name, ck_sql)
                if 'uq_crm_opp_quotations_opp_rev' not in q_uniques:
                    batch_op.create_unique_constraint('uq_crm_opp_quotations_opp_rev', ['opportunity_id', 'revision_number'])
        else:
            for ck_name, ck_sql in checks_to_add:
                if ck_name not in q_checks:
                    op.create_check_constraint(ck_name, 'crm_opportunity_quotations', ck_sql)
            if 'uq_crm_opp_quotations_opp_rev' not in q_uniques:
                op.create_unique_constraint('uq_crm_opp_quotations_opp_rev', 'crm_opportunity_quotations', ['opportunity_id', 'revision_number'])

        if 'ix_opp_quote_parent_ver' not in q_indexes:
            op.create_index('ix_opp_quote_parent_ver', 'crm_opportunity_quotations', ['parent_version_id'], unique=False)

        if 'uq_crm_opp_one_active_quotation' not in q_indexes:
            where_active = sa.text("is_active = true") if is_pg else sa.text("is_active = 1")
            op.create_index(
                'uq_crm_opp_one_active_quotation',
                'crm_opportunity_quotations',
                ['opportunity_id'],
                unique=True,
                postgresql_where=where_active,
                sqlite_where=where_active,
            )

        if 'uq_opp_quote_activation_idem' not in q_indexes:
            where_idem = sa.text("activation_idempotency_key IS NOT NULL")
            op.create_index(
                'uq_opp_quote_activation_idem',
                'crm_opportunity_quotations',
                ['activation_idempotency_key'],
                unique=True,
                postgresql_where=where_idem,
                sqlite_where=where_idem,
            )

    if 'crm_opportunity_quotation_items' in tables:
        qi_cols = [c['name'] for c in inspector.get_columns('crm_opportunity_quotation_items')]
        qi_checks = [ck['name'] for ck in inspector.get_check_constraints('crm_opportunity_quotation_items')] if hasattr(inspector, 'get_check_constraints') else []

        if 'sr_no' not in qi_cols:
            op.add_column('crm_opportunity_quotation_items', sa.Column('sr_no', sa.Integer(), server_default='1', nullable=False))
        if 'notes' not in qi_cols:
            op.add_column('crm_opportunity_quotation_items', sa.Column('notes', sa.Text(), nullable=True))

        bind.execute(sa.text("UPDATE crm_opportunity_quotation_items SET quantity = 1 WHERE quantity IS NULL OR quantity <= 0"))

        if is_sqlite:
            with op.batch_alter_table('crm_opportunity_quotation_items') as batch_op:
                batch_op.alter_column(
                    'quantity',
                    type_=sa.Numeric(18, 4),
                    existing_type=sa.Integer(),
                    nullable=False,
                    server_default='1',
                )
                if 'ck_quotation_item_qty_pos' not in qi_checks:
                    batch_op.create_check_constraint('ck_quotation_item_qty_pos', 'quantity > 0')
        else:
            op.alter_column(
                'crm_opportunity_quotation_items',
                'quantity',
                type_=sa.Numeric(18, 4),
                existing_type=sa.Integer(),
                nullable=False,
                server_default='1',
                postgresql_using='quantity::numeric(18,4)',
            )
            if 'ck_quotation_item_qty_pos' not in qi_checks:
                op.create_check_constraint('ck_quotation_item_qty_pos', 'crm_opportunity_quotation_items', 'quantity > 0')


def downgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    is_sqlite = bind.dialect.name == "sqlite"
    tables = inspector.get_table_names()

    if 'crm_opportunity_quotation_items' in tables:
        qi_cols = [c['name'] for c in inspector.get_columns('crm_opportunity_quotation_items')]
        qi_checks = [ck['name'] for ck in inspector.get_check_constraints('crm_opportunity_quotation_items')] if hasattr(inspector, 'get_check_constraints') else []
        if is_sqlite:
            with op.batch_alter_table('crm_opportunity_quotation_items') as batch_op:
                if 'ck_quotation_item_qty_pos' in qi_checks:
                    batch_op.drop_constraint('ck_quotation_item_qty_pos', type_='check')
                batch_op.alter_column('quantity', type_=sa.Integer(), existing_type=sa.Numeric(18, 4), nullable=False, server_default='1')
        else:
            if 'ck_quotation_item_qty_pos' in qi_checks:
                op.drop_constraint('ck_quotation_item_qty_pos', 'crm_opportunity_quotation_items', type_='check')
            op.alter_column('crm_opportunity_quotation_items', 'quantity', type_=sa.Integer(), existing_type=sa.Numeric(18, 4), nullable=False, server_default='1', postgresql_using='ROUND(quantity)::integer')
        for col in ('notes', 'sr_no'):
            if col in qi_cols:
                op.drop_column('crm_opportunity_quotation_items', col)

    if 'crm_opportunity_quotations' in tables:
        q_cols = [c['name'] for c in inspector.get_columns('crm_opportunity_quotations')]
        q_indexes = [ix['name'] for ix in inspector.get_indexes('crm_opportunity_quotations')]
        q_uniques = [uq['name'] for uq in inspector.get_unique_constraints('crm_opportunity_quotations')]
        q_checks = [ck['name'] for ck in inspector.get_check_constraints('crm_opportunity_quotations')] if hasattr(inspector, 'get_check_constraints') else []
        q_fks = [fk['name'] for fk in inspector.get_foreign_keys('crm_opportunity_quotations')]

        for ix_name in ('uq_opp_quote_activation_idem', 'uq_crm_opp_one_active_quotation', 'ix_opp_quote_parent_ver'):
            if ix_name in q_indexes:
                op.drop_index(ix_name, table_name='crm_opportunity_quotations')

        check_names = [
            'ck_opp_quote_draft_lifecycle_clean',
            'ck_opp_quote_active_consistency',
            'ck_opp_quote_status_valid',
            'ck_opp_quote_kind_attn_title',
            'ck_opp_quote_addr_type',
        ]
        if is_sqlite:
            with op.batch_alter_table('crm_opportunity_quotations') as batch_op:
                if 'uq_crm_opp_quotations_opp_rev' in q_uniques:
                    batch_op.drop_constraint('uq_crm_opp_quotations_opp_rev', type_='unique')
                for ck_name in check_names:
                    if ck_name in q_checks:
                        batch_op.drop_constraint(ck_name, type_='check')
        else:
            if 'uq_crm_opp_quotations_opp_rev' in q_uniques:
                op.drop_constraint('uq_crm_opp_quotations_opp_rev', 'crm_opportunity_quotations', type_='unique')
            for ck_name in check_names:
                if ck_name in q_checks:
                    op.drop_constraint(ck_name, 'crm_opportunity_quotations', type_='check')
            for fk_name in ('fk_opp_quote_deactivated_by', 'fk_opp_quote_activated_by', 'fk_opp_quote_parent_ver'):
                if fk_name in q_fks:
                    op.drop_constraint(fk_name, 'crm_opportunity_quotations', type_='foreignkey')
            op.alter_column('crm_opportunity_quotations', 'is_active', server_default=sa.true(), existing_type=sa.Boolean(), existing_nullable=False)

        for col_name in (
            'activation_idempotency_key',
            'deactivation_reason',
            'deactivated_by_id',
            'deactivated_at',
            'activated_by_id',
            'activated_at',
            'kind_attention_name',
            'kind_attention_title',
            'address_snapshot',
            'selected_address_type',
            'parent_version_id',
            'reference_name',
        ):
            if col_name in q_cols:
                op.drop_column('crm_opportunity_quotations', col_name)
