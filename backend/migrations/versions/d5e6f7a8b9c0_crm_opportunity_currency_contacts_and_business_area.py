"""Add Currency exchange_rate, Opportunity currency_id FK, additional contacts, and normalize Business Area

Revision ID: d5e6f7a8b9c0
Revises: c4d5e6f7a8b9
Create Date: 2026-12-12 15:05:00.000000

"""
from typing import Sequence, Union
import uuid
from datetime import datetime, timezone
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd5e6f7a8b9c0'
down_revision: Union[str, None] = 'c4d5e6f7a8b9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


DEFAULT_CURRENCY_META = {
    'INR': ('Indian Rupee', '₹', 1.0, True),
    'USD': ('US Dollar', '$', 83.5, False),
    'EUR': ('Euro', '€', 90.0, False),
    'GBP': ('British Pound', '£', 105.0, False),
    'AED': ('UAE Dirham', 'AED', 22.7, False),
    'SGD': ('Singapore Dollar', 'S$', 62.0, False),
}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    # 1. Add exchange_rate to crm_currencies
    if 'crm_currencies' in tables:
        curr_cols = {c['name'] for c in inspector.get_columns('crm_currencies')}
        if 'exchange_rate' not in curr_cols:
            op.add_column(
                'crm_currencies',
                sa.Column('exchange_rate', sa.Numeric(18, 6), nullable=False, server_default='1.0'),
            )
            if bind.dialect.name != 'sqlite':
                op.create_check_constraint(
                    'ck_crm_currency_exchange_rate_pos',
                    'crm_currencies',
                    'exchange_rate > 0',
                )

    # 2. Add currency_id to crm_opportunities & backfill from existing currency codes
    if 'crm_opportunities' in tables:
        opp_cols = {c['name'] for c in inspector.get_columns('crm_opportunities')}
        if 'currency_id' not in opp_cols:
            if bind.dialect.name == 'sqlite':
                with op.batch_alter_table('crm_opportunities') as batch_op:
                    batch_op.add_column(sa.Column('currency_id', sa.String(length=36), nullable=True))
            else:
                op.add_column(
                    'crm_opportunities',
                    sa.Column(
                        'currency_id',
                        sa.String(length=36),
                        sa.ForeignKey('crm_currencies.id', ondelete='RESTRICT'),
                        nullable=True,
                    ),
                )
            op.create_index('ix_crm_opportunities_currency_id', 'crm_opportunities', ['currency_id'], unique=False)

        # Map existing Opportunity currency codes to Currency Master records
        if 'crm_currencies' in tables:
            existing_codes = {
                row[0].upper(): row[1]
                for row in bind.execute(sa.text("SELECT code, id FROM crm_currencies")).fetchall()
                if row[0]
            }
            opp_currencies = [
                row[0]
                for row in bind.execute(sa.text("SELECT DISTINCT currency FROM crm_opportunities WHERE currency IS NOT NULL")).fetchall()
                if row[0]
            ]
            now = datetime.now(timezone.utc)
            for raw_code in opp_currencies:
                code = str(raw_code).strip().upper()
                if not code:
                    continue
                if code not in existing_codes:
                    name, symbol, rate, is_def = DEFAULT_CURRENCY_META.get(code, (code, code, 1.0, False))
                    new_id = str(uuid.uuid4())
                    bind.execute(
                        sa.text(
                            "INSERT INTO crm_currencies (id, code, name, symbol, exchange_rate, is_default, is_active, created_at, updated_at) "
                            "VALUES (:id, :code, :name, :symbol, :rate, :is_default, :is_active, :created_at, :updated_at)"
                        ),
                        {
                            "id": new_id,
                            "code": code,
                            "name": name,
                            "symbol": symbol,
                            "rate": rate,
                            "is_default": is_def,
                            "is_active": True,
                            "created_at": now,
                            "updated_at": now,
                        },
                    )
                    existing_codes[code] = new_id

            for code, cid in existing_codes.items():
                bind.execute(
                    sa.text(
                        "UPDATE crm_opportunities SET currency_id = :cid "
                        "WHERE UPPER(TRIM(currency)) = :code AND currency_id IS NULL"
                    ),
                    {"cid": cid, "code": code},
                )

        # 3. Safely normalize legacy Business Area values to 'WWT'
        bind.execute(
            sa.text(
                "UPDATE crm_opportunities SET business_area = 'WWT' "
                "WHERE LOWER(TRIM(business_area)) IN ('wastewater treatment (wwt)', 'waste water', 'wastewater', 'wwt')"
            )
        )

    # 4. Create crm_opportunity_additional_contacts association table
    if 'crm_opportunity_additional_contacts' not in tables:
        op.create_table(
            'crm_opportunity_additional_contacts',
            sa.Column(
                'opportunity_id',
                sa.String(length=36),
                sa.ForeignKey('crm_opportunities.id', ondelete='CASCADE'),
                primary_key=True,
            ),
            sa.Column(
                'contact_id',
                sa.String(length=36),
                sa.ForeignKey('contacts.id', ondelete='CASCADE'),
                primary_key=True,
            ),
            sa.Column('created_at', sa.DateTime(), nullable=True),
        )
    else:
        actual_cols = {c['name'] for c in inspector.get_columns('crm_opportunity_additional_contacts')}
        missing_cols = sorted({'opportunity_id', 'contact_id', 'created_at'} - actual_cols)
        if missing_cols:
            raise RuntimeError(
                f"Migration d5e6f7a8b9c0 aborted: pre-existing 'crm_opportunity_additional_contacts' "
                f"missing columns: {missing_cols}"
            )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'crm_opportunity_additional_contacts' in tables:
        op.drop_table('crm_opportunity_additional_contacts')

    if 'crm_opportunities' in tables:
        opp_cols = {c['name'] for c in inspector.get_columns('crm_opportunities')}
        if 'currency_id' in opp_cols:
            op.drop_index('ix_crm_opportunities_currency_id', table_name='crm_opportunities')
            if bind.dialect.name == 'sqlite':
                with op.batch_alter_table('crm_opportunities') as batch_op:
                    batch_op.drop_column('currency_id')
            else:
                op.drop_column('crm_opportunities', 'currency_id')

    if 'crm_currencies' in tables:
        curr_cols = {c['name'] for c in inspector.get_columns('crm_currencies')}
        if 'exchange_rate' in curr_cols:
            if bind.dialect.name != 'sqlite':
                op.drop_constraint('ck_crm_currency_exchange_rate_pos', 'crm_currencies', type_='check')
            op.drop_column('crm_currencies', 'exchange_rate')
