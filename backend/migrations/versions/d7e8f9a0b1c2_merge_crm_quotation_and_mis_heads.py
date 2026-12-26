"""Merge CRM Quotation/PriceList head (c0d1e2f3a4b5) and MIS head (c6d7e8f9a0b1)

Revision ID: d7e8f9a0b1c2
Revises: c0d1e2f3a4b5, c6d7e8f9a0b1
Create Date: 2026-12-26 15:40:00.000000

"""
import re
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd7e8f9a0b1c2'
down_revision: Union[str, Sequence[str], None] = ('c0d1e2f3a4b5', 'c6d7e8f9a0b1')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA_ALLOW_RE = re.compile(r"^(public|test_p3_[0-9a-f]{12})$")

MIS_DML_TABLES = (
    "mis_user_profiles",
    "mis_records",
    "mis_activities",
    "mis_history",
    "mis_absences",
)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    cur_schema = bind.execute(sa.text("SELECT current_schema()")).scalar() or "public"
    if not SCHEMA_ALLOW_RE.fullmatch(cur_schema):
        return
    q_schema = '"' + cur_schema.replace('"', '""') + '"'

    has_app_user = bind.execute(
        sa.text("SELECT 1 FROM pg_roles WHERE rolname = 'revy_app_user'")
    ).scalar()
    if not has_app_user:
        return

    for tbl in MIS_DML_TABLES:
        exists = bind.execute(
            sa.text(
                "SELECT 1 FROM information_schema.tables "
                "WHERE table_schema = :s AND table_name = :t"
            ),
            {"s": cur_schema, "t": tbl},
        ).scalar()
        if exists:
            op.execute(
                sa.text(
                    f'GRANT SELECT, INSERT, UPDATE, DELETE ON {q_schema}."{tbl}" TO "revy_app_user"'
                )
            )


def downgrade() -> None:
    # Merge revision: no schema objects dropped on downgrade.
    pass
