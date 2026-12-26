"""CRM Account structured addresses, reconciliation status, and hierarchy check

Revision ID: b1c2d3e4f5a6
Revises: a4b5c6d7e8f9
Create Date: 2026-12-01 10:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.engine.reflection import Inspector


# revision identifiers, used by Alembic.
revision: str = 'b1c2d3e4f5a6'
down_revision: Union[str, None] = 'a4b5c6d7e8f9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    is_sqlite = bind.dialect.name == "sqlite"
    tables = inspector.get_table_names()

    if 'accounts' not in tables:
        return

    acc_cols = [c['name'] for c in inspector.get_columns('accounts')]
    existing_indexes = [ix['name'] for ix in inspector.get_indexes('accounts')]
    existing_checks = [ck['name'] for ck in inspector.get_check_constraints('accounts')] if hasattr(inspector, 'get_check_constraints') else []
    existing_fks = [fk['name'] for fk in inspector.get_foreign_keys('accounts')]

    new_columns = [
        ('office_plot_number', sa.String(length=100), True, None),
        ('street_address', sa.String(length=255), True, None),
        ('pin_code', sa.String(length=20), True, None),
        ('billing_office_plot_number', sa.String(length=100), True, None),
        ('billing_street_address', sa.String(length=255), True, None),
        ('billing_city', sa.String(length=100), True, None),
        ('billing_state', sa.String(length=100), True, None),
        ('billing_pin_code', sa.String(length=20), True, None),
        ('billing_country', sa.String(length=100), True, None),
        ('shipping_office_plot_number', sa.String(length=100), True, None),
        ('shipping_street_address', sa.String(length=255), True, None),
        ('shipping_city', sa.String(length=100), True, None),
        ('shipping_state', sa.String(length=100), True, None),
        ('shipping_pin_code', sa.String(length=20), True, None),
        ('shipping_country', sa.String(length=100), True, None),
        ('address_reconciliation_status', sa.String(length=30), False, 'NOT_REVIEWED'),
        ('address_reconciliation_notes', sa.Text(), True, None),
        ('address_reconciled_at', sa.DateTime(), True, None),
        ('address_reconciled_by_id', sa.String(length=36), True, None),
    ]

    for col_name, col_type, nullable, server_default in new_columns:
        if col_name not in acc_cols:
            kwargs = {'nullable': nullable}
            if server_default is not None:
                kwargs['server_default'] = server_default
            op.add_column('accounts', sa.Column(col_name, col_type, **kwargs))

    if 'users' in tables and 'fk_accounts_addr_reconciled_by' not in existing_fks and not is_sqlite:
        op.create_foreign_key(
            'fk_accounts_addr_reconciled_by',
            'accounts',
            'users',
            ['address_reconciled_by_id'],
            ['id'],
            ondelete='SET NULL',
        )

    # Pre-check for pre-existing self-parent or cycles before adding constraint
    self_parent_count = bind.execute(
        sa.text("SELECT count(*) FROM accounts WHERE parent_account_id IS NOT NULL AND parent_account_id = id")
    ).scalar() or 0
    if self_parent_count > 0:
        raise RuntimeError(
            f"Migration b1c2d3e4f5a6 aborted: {self_parent_count} account(s) reference themselves as parent_account_id."
        )

    # Check multi-hop cycles in existing accounts
    parent_rows = bind.execute(
        sa.text("SELECT id, parent_account_id FROM accounts WHERE parent_account_id IS NOT NULL")
    ).fetchall()
    parent_map = {str(r[0]): str(r[1]) for r in parent_rows}
    for start_id in parent_map:
        seen = {start_id}
        curr = parent_map.get(start_id)
        depth = 0
        while curr is not None and depth < 50:
            if curr in seen:
                raise RuntimeError(
                    f"Migration b1c2d3e4f5a6 aborted: account hierarchy cycle detected involving account id={start_id}."
                )
            seen.add(curr)
            curr = parent_map.get(curr)
            depth += 1

    # Conservative hybrid legacy backfill (P3-DEC-05):
    # - Preserve legacy address, billing_address, shipping_address 100% untouched.
    # - Never auto-promote to 'VERIFIED'.
    # - Mark 'PARTIALLY_RECONCILED' only when non-ambiguous structured fields (city/state/country)
    #   coexist with unparsed legacy text; flag ambiguous legacy fields in notes.
    rows = bind.execute(
        sa.text(
            "SELECT id, address, billing_address, shipping_address, city, state, country "
            "FROM accounts"
        )
    ).fetchall()
    for row in rows:
        acc_id, legacy_office, legacy_bill, legacy_ship, city, state, country = row
        missing_notes = []
        if legacy_office and str(legacy_office).strip():
            missing_notes.append("office: legacy 'address' requires structured verification")
        if legacy_bill and str(legacy_bill).strip():
            missing_notes.append("billing: legacy 'billing_address' requires structured verification")
        if legacy_ship and str(legacy_ship).strip():
            missing_notes.append("shipping: legacy 'shipping_address' requires structured verification")

        has_non_ambiguous = any(bool(v and str(v).strip()) for v in (city, state, country))
        if missing_notes and has_non_ambiguous:
            recon_status = 'PARTIALLY_RECONCILED'
        else:
            recon_status = 'NOT_REVIEWED'

        notes_val = "; ".join(missing_notes) if missing_notes else None
        bind.execute(
            sa.text(
                "UPDATE accounts "
                "SET address_reconciliation_status = :status, "
                "    address_reconciliation_notes = COALESCE(address_reconciliation_notes, :notes) "
                "WHERE id = :id"
            ),
            {"status": recon_status, "notes": notes_val, "id": acc_id},
        )

    # Constraints and indexes
    if is_sqlite:
        with op.batch_alter_table('accounts') as batch_op:
            if 'ck_accounts_no_self_parent' not in existing_checks:
                batch_op.create_check_constraint(
                    'ck_accounts_no_self_parent',
                    'parent_account_id IS NULL OR parent_account_id <> id',
                )
            if 'ck_accounts_addr_recon_status' not in existing_checks:
                batch_op.create_check_constraint(
                    'ck_accounts_addr_recon_status',
                    "address_reconciliation_status IN ('NOT_REVIEWED', 'PARTIALLY_RECONCILED', 'VERIFIED')",
                )
    else:
        if 'ck_accounts_no_self_parent' not in existing_checks:
            op.create_check_constraint(
                'ck_accounts_no_self_parent',
                'accounts',
                'parent_account_id IS NULL OR parent_account_id <> id',
            )
        if 'ck_accounts_addr_recon_status' not in existing_checks:
            op.create_check_constraint(
                'ck_accounts_addr_recon_status',
                'accounts',
                "address_reconciliation_status IN ('NOT_REVIEWED', 'PARTIALLY_RECONCILED', 'VERIFIED')",
            )

    if 'ix_accounts_pin_code' not in existing_indexes:
        op.create_index('ix_accounts_pin_code', 'accounts', ['pin_code'], unique=False)
    if 'ix_accounts_addr_recon_status' not in existing_indexes:
        op.create_index('ix_accounts_addr_recon_status', 'accounts', ['address_reconciliation_status'], unique=False)
    if 'ix_crm_accounts_parent_account_id' not in existing_indexes and 'ix_accounts_parent_account_id' not in existing_indexes:
        op.create_index('ix_crm_accounts_parent_account_id', 'accounts', ['parent_account_id'], unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    is_sqlite = bind.dialect.name == "sqlite"
    tables = inspector.get_table_names()

    if 'accounts' not in tables:
        return

    existing_indexes = [ix['name'] for ix in inspector.get_indexes('accounts')]
    existing_checks = [ck['name'] for ck in inspector.get_check_constraints('accounts')] if hasattr(inspector, 'get_check_constraints') else []
    existing_fks = [fk['name'] for fk in inspector.get_foreign_keys('accounts')]
    acc_cols = [c['name'] for c in inspector.get_columns('accounts')]

    for ix_name in ('ix_crm_accounts_parent_account_id', 'ix_accounts_addr_recon_status', 'ix_accounts_pin_code'):
        if ix_name in existing_indexes:
            op.drop_index(ix_name, table_name='accounts')

    if is_sqlite:
        with op.batch_alter_table('accounts') as batch_op:
            if 'ck_accounts_addr_recon_status' in existing_checks:
                batch_op.drop_constraint('ck_accounts_addr_recon_status', type_='check')
            if 'ck_accounts_no_self_parent' in existing_checks:
                batch_op.drop_constraint('ck_accounts_no_self_parent', type_='check')
    else:
        if 'ck_accounts_addr_recon_status' in existing_checks:
            op.drop_constraint('ck_accounts_addr_recon_status', 'accounts', type_='check')
        if 'ck_accounts_no_self_parent' in existing_checks:
            op.drop_constraint('ck_accounts_no_self_parent', 'accounts', type_='check')
        if 'fk_accounts_addr_reconciled_by' in existing_fks:
            op.drop_constraint('fk_accounts_addr_reconciled_by', 'accounts', type_='foreignkey')

    cols_to_drop = [
        'address_reconciled_by_id',
        'address_reconciled_at',
        'address_reconciliation_notes',
        'address_reconciliation_status',
        'shipping_country',
        'shipping_pin_code',
        'shipping_state',
        'shipping_city',
        'shipping_street_address',
        'shipping_office_plot_number',
        'billing_country',
        'billing_pin_code',
        'billing_state',
        'billing_city',
        'billing_street_address',
        'billing_office_plot_number',
        'pin_code',
        'street_address',
        'office_plot_number',
    ]
    for col_name in cols_to_drop:
        if col_name in acc_cols:
            op.drop_column('accounts', col_name)
