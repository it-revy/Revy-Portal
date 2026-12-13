"""Merge Branch A (Quotation Mgmt, Opp Items, Opp Enhancements) and Branch B (Phase 3 & Breakfast)

Revision ID: e6f7a8b9c0d1
Revises: d5e6f7a8b9c0, f5a6b7c8d9e0
Create Date: 2026-12-12 16:45:00.000000

"""
import re
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e6f7a8b9c0d1'
down_revision: Union[str, Sequence[str], None] = ('d5e6f7a8b9c0', 'f5a6b7c8d9e0')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA_ALLOW_RE = re.compile(r"^(public|test_p3_[0-9a-f]{12})$")

NEW_CRM_SEL_INS_UPD_TABLES = (
    "crm_price_lists",
    "crm_quotations",
)

NEW_CRM_SEL_INS_DEL_TABLES = (
    "crm_opportunity_additional_contacts",
)

NEW_CRM_FULL_DML_TABLES = (
    "crm_price_list_items",
    "crm_quotation_items",
    "crm_opportunity_items",
)


def _validated_quoted_schema(bind) -> str:
    cur_schema = bind.execute(sa.text("SELECT pg_catalog.current_schema()")).scalar_one()
    if not isinstance(cur_schema, str) or not SCHEMA_ALLOW_RE.fullmatch(cur_schema):
        raise RuntimeError(f"ISOLATION GUARD: Unexpected schema {cur_schema!r} in e6f7a8b9c0d1.")
    return '"' + cur_schema.replace('"', '""') + '"'


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    q_schema = _validated_quoted_schema(bind)
    sel_ins_upd_sql = ", ".join(f"'{t}'" for t in NEW_CRM_SEL_INS_UPD_TABLES)
    sel_ins_del_sql = ", ".join(f"'{t}'" for t in NEW_CRM_SEL_INS_DEL_TABLES)
    full_dml_sql = ", ".join(f"'{t}'" for t in NEW_CRM_FULL_DML_TABLES)

    bind.execute(
        sa.text(
            f"""
            DO $$
            DECLARE
                v_tbl TEXT;
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'revy_app_user') THEN
                    EXECUTE 'REVOKE CREATE ON SCHEMA ' || {repr(q_schema)} || ' FROM "revy_app_user", PUBLIC';
                    EXECUTE 'GRANT USAGE ON SCHEMA ' || {repr(q_schema)} || ' TO "revy_app_user"';

                    FOR v_tbl IN SELECT unnest(ARRAY[{sel_ins_upd_sql}]) LOOP
                        IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_tables WHERE schemaname = pg_catalog.current_schema() AND tablename = v_tbl) THEN
                            RAISE EXCEPTION 'MERGE MIGRATION ERROR: Expected table %.% does not exist', pg_catalog.current_schema(), v_tbl;
                        END IF;
                        EXECUTE format('REVOKE ALL ON {q_schema}.%I FROM "revy_app_user"', v_tbl);
                        EXECUTE format('GRANT SELECT, INSERT, UPDATE ON {q_schema}.%I TO "revy_app_user"', v_tbl);
                    END LOOP;

                    FOR v_tbl IN SELECT unnest(ARRAY[{sel_ins_del_sql}]) LOOP
                        IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_tables WHERE schemaname = pg_catalog.current_schema() AND tablename = v_tbl) THEN
                            RAISE EXCEPTION 'MERGE MIGRATION ERROR: Expected table %.% does not exist', pg_catalog.current_schema(), v_tbl;
                        END IF;
                        EXECUTE format('REVOKE ALL ON {q_schema}.%I FROM "revy_app_user"', v_tbl);
                        EXECUTE format('GRANT SELECT, INSERT, DELETE ON {q_schema}.%I TO "revy_app_user"', v_tbl);
                    END LOOP;

                    FOR v_tbl IN SELECT unnest(ARRAY[{full_dml_sql}]) LOOP
                        IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_tables WHERE schemaname = pg_catalog.current_schema() AND tablename = v_tbl) THEN
                            RAISE EXCEPTION 'MERGE MIGRATION ERROR: Expected table %.% does not exist', pg_catalog.current_schema(), v_tbl;
                        END IF;
                        EXECUTE format('REVOKE ALL ON {q_schema}.%I FROM "revy_app_user"', v_tbl);
                        EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON {q_schema}.%I TO "revy_app_user"', v_tbl);
                    END LOOP;
                END IF;
            END
            $$;
            """
        )
    )


def downgrade() -> None:
    # Structural merge revision: parent branch downgrades handle table/column removal.
    pass
