"""Move client_status to crm_opportunities and add currency_id FK to leads

Revision ID: f7a8b9c0d1e2
Revises: e6f7a8b9c0d1
Create Date: 2026-12-13 23:15:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f7a8b9c0d1e2'
down_revision: Union[str, None] = 'e6f7a8b9c0d1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    # 1. Add client_status to crm_opportunities (nullable so historical rows remain intact)
    if 'crm_opportunities' in tables:
        opp_cols = {c['name'] for c in inspector.get_columns('crm_opportunities')}
        if 'client_status' not in opp_cols:
            op.add_column(
                'crm_opportunities',
                sa.Column('client_status', sa.String(length=50), nullable=True),
            )
            if bind.dialect.name != 'sqlite':
                op.create_check_constraint(
                    'ck_crm_opportunities_client_status',
                    'crm_opportunities',
                    "client_status IS NULL OR client_status IN ('New', 'Existing')",
                )

    # 2. Add currency_id FK to leads (nullable so historical rows remain intact without silent overwrite)
    #    and make legacy leads.client_status nullable without deleting historical data.
    if 'leads' in tables:
        lead_cols = {c['name']: c for c in inspector.get_columns('leads')}
        if 'currency_id' not in lead_cols:
            if bind.dialect.name == 'sqlite':
                with op.batch_alter_table('leads') as batch_op:
                    batch_op.add_column(sa.Column('currency_id', sa.String(length=36), nullable=True))
            else:
                op.add_column(
                    'leads',
                    sa.Column(
                        'currency_id',
                        sa.String(length=36),
                        sa.ForeignKey('crm_currencies.id', ondelete='RESTRICT'),
                        nullable=True,
                    ),
                )
            existing_indexes = {ix['name'] for ix in inspector.get_indexes('leads')}
            if 'ix_leads_currency_id' not in existing_indexes:
                op.create_index('ix_leads_currency_id', 'leads', ['currency_id'], unique=False)

        if 'client_status' in lead_cols and not lead_cols['client_status'].get('nullable', True):
            if bind.dialect.name == 'sqlite':
                with op.batch_alter_table('leads') as batch_op:
                    batch_op.alter_column(
                        'client_status',
                        existing_type=sa.String(length=50),
                        nullable=True,
                    )
            else:
                op.alter_column(
                    'leads',
                    'client_status',
                    existing_type=sa.String(length=50),
                    nullable=True,
                )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'leads' in tables:
        lead_cols = {c['name'] for c in inspector.get_columns('leads')}
        existing_indexes = {ix['name'] for ix in inspector.get_indexes('leads')}
        if 'ix_leads_currency_id' in existing_indexes:
            op.drop_index('ix_leads_currency_id', table_name='leads')
        if 'currency_id' in lead_cols:
            if bind.dialect.name == 'sqlite':
                with op.batch_alter_table('leads') as batch_op:
                    batch_op.drop_column('currency_id')
            else:
                op.drop_column('leads', 'currency_id')

    if 'crm_opportunities' in tables:
        opp_cols = {c['name'] for c in inspector.get_columns('crm_opportunities')}
        if 'client_status' in opp_cols:
            if bind.dialect.name != 'sqlite':
                existing_checks = {ck['name'] for ck in inspector.get_check_constraints('crm_opportunities')}
                if 'ck_crm_opportunities_client_status' in existing_checks:
                    op.drop_constraint('ck_crm_opportunities_client_status', 'crm_opportunities', type_='check')
            if bind.dialect.name == 'sqlite':
                with op.batch_alter_table('crm_opportunities') as batch_op:
                    batch_op.drop_column('client_status')
            else:
                op.drop_column('crm_opportunities', 'client_status')
