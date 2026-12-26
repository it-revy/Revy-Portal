"""Add breakfast_temporary_requests table to resolve ORM/Alembic schema drift

Revision ID: f5a6b7c8d9e0
Revises: e4f5a6b7c8d9
Create Date: 2026-12-05 10:30:00.000000

"""
import re
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f5a6b7c8d9e0'
down_revision: Union[str, None] = 'e4f5a6b7c8d9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA_ALLOW_RE = re.compile(r"^(public|test_p3_[0-9a-f]{12})$")

EXPECTED_INDEXES = (
    ("ix_breakfast_temporary_requests_request_id", ["request_id"], True),
    ("ix_breakfast_temporary_requests_employee_id", ["employee_id"], False),
    ("ix_breakfast_temporary_requests_requested_date", ["requested_date"], False),
    ("ix_breakfast_temporary_requests_status", ["status"], False),
    ("ix_temp_req_emp_date", ["employee_id", "requested_date"], False),
)


def _validated_quoted_schema(bind) -> str:
    cur_schema = bind.execute(sa.text("SELECT pg_catalog.current_schema()")).scalar_one()
    if not isinstance(cur_schema, str) or not SCHEMA_ALLOW_RE.fullmatch(cur_schema):
        raise RuntimeError(f"ISOLATION GUARD: Unexpected schema {cur_schema!r} in f5a6b7c8d9e0.")
    return '"' + cur_schema.replace('"', '""') + '"'


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "breakfast_temporary_requests" not in tables:
        op.create_table(
            "breakfast_temporary_requests",
            sa.Column("id", sa.String(length=36), nullable=False),
            sa.Column("request_id", sa.String(length=100), nullable=False),
            sa.Column("employee_id", sa.String(length=50), nullable=False),
            sa.Column("employee_name", sa.String(length=150), nullable=False),
            sa.Column("requested_date", sa.String(length=10), nullable=False),
            sa.Column("quantity", sa.Float(), server_default=sa.text("1.0"), nullable=False),
            sa.Column("status", sa.String(length=50), server_default=sa.text("'CONFIRMED'"), nullable=False),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
            sa.PrimaryKeyConstraint("id"),
        )
        existing_indexes = set()
    else:
        actual_cols = {c["name"] for c in inspector.get_columns("breakfast_temporary_requests")}
        expected_cols = {
            "id", "request_id", "employee_id", "employee_name",
            "requested_date", "quantity", "status", "notes", "created_at", "updated_at",
        }
        missing_cols = sorted(expected_cols - actual_cols)
        if missing_cols:
            raise RuntimeError(
                f"Migration f5a6b7c8d9e0 aborted: pre-existing 'breakfast_temporary_requests' "
                f"missing columns: {missing_cols}"
            )
        existing_indexes = {idx["name"] for idx in inspector.get_indexes("breakfast_temporary_requests")}

    for idx_name, idx_cols, is_unique in EXPECTED_INDEXES:
        if idx_name not in existing_indexes:
            op.create_index(idx_name, "breakfast_temporary_requests", idx_cols, unique=is_unique)

    if bind.dialect.name == "postgresql":
        q_schema = _validated_quoted_schema(bind)
        bind.execute(
            sa.text(
                f"""
                DO $$
                BEGIN
                    IF EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'revy_app_user') THEN
                        REVOKE ALL ON {q_schema}."breakfast_temporary_requests" FROM "revy_app_user";
                        GRANT SELECT, INSERT, UPDATE ON {q_schema}."breakfast_temporary_requests" TO "revy_app_user";
                    END IF;
                END
                $$;
                """
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    if "breakfast_temporary_requests" in tables:
        existing_indexes = {idx["name"] for idx in inspector.get_indexes("breakfast_temporary_requests")}
        for idx_name, _, _ in reversed(EXPECTED_INDEXES):
            if idx_name in existing_indexes:
                op.drop_index(idx_name, table_name="breakfast_temporary_requests")
        op.drop_table("breakfast_temporary_requests")
