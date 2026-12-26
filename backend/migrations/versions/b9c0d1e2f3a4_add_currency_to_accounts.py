"""Add currency_id and currency columns to accounts table

Revision ID: b9c0d1e2f3a4
Revises: a8b9c0d1e2f3
Create Date: 2026-12-19 14:50:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b9c0d1e2f3a4'
down_revision: Union[str, None] = 'a8b9c0d1e2f3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'accounts' not in tables:
        return

    acc_cols = {c['name'] for c in inspector.get_columns('accounts')}
    if 'currency_id' not in acc_cols:
        if bind.dialect.name == 'sqlite':
            with op.batch_alter_table('accounts') as batch_op:
                batch_op.add_column(sa.Column('currency_id', sa.String(length=36), nullable=True))
        else:
            op.add_column(
                'accounts',
                sa.Column(
                    'currency_id',
                    sa.String(length=36),
                    sa.ForeignKey('crm_currencies.id', ondelete='RESTRICT'),
                    nullable=True,
                ),
            )
        existing_indexes = {ix['name'] for ix in inspector.get_indexes('accounts')}
        if 'ix_accounts_currency_id' not in existing_indexes:
            op.create_index('ix_accounts_currency_id', 'accounts', ['currency_id'], unique=False)

    if 'currency' not in acc_cols:
        op.add_column('accounts', sa.Column('currency', sa.String(length=10), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if 'accounts' not in inspector.get_table_names():
        return

    acc_cols = {c['name'] for c in inspector.get_columns('accounts')}
    existing_indexes = {ix['name'] for ix in inspector.get_indexes('accounts')}
    if 'ix_accounts_currency_id' in existing_indexes:
        op.drop_index('ix_accounts_currency_id', table_name='accounts')
    if 'currency' in acc_cols:
        if bind.dialect.name == 'sqlite':
            with op.batch_alter_table('accounts') as batch_op:
                batch_op.drop_column('currency')
        else:
            op.drop_column('accounts', 'currency')
    if 'currency_id' in acc_cols:
        if bind.dialect.name == 'sqlite':
            with op.batch_alter_table('accounts') as batch_op:
                batch_op.drop_column('currency_id')
        else:
            op.drop_column('accounts', 'currency_id')
