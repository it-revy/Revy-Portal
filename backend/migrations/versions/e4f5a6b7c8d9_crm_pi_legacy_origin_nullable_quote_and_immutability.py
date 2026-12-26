"""CRM PI legacy origin, nullable quotation_id, ON DELETE RESTRICT, immutability triggers, and SECURITY DEFINER lifecycle functions

Revision ID: e4f5a6b7c8d9
Revises: d3e4f5a6b7c8
Create Date: 2026-12-01 10:45:00.000000

"""
import re
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.engine.reflection import Inspector


# revision identifiers, used by Alembic.
revision: str = 'e4f5a6b7c8d9'
down_revision: Union[str, None] = 'd3e4f5a6b7c8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA_ALLOW_RE = re.compile(r"^(public|test_p3_[0-9a-f]{12})$")

# 71-table least-privilege runtime permission matrix (Architecture Sec. 1.2)
APP_USER_SELECT_ONLY_TABLES = (
    "alembic_version",
    "departments",
    "files",
    "crm_proforma_invoices",
    "crm_proforma_invoice_revisions",
    "crm_proforma_invoice_items",
)

APP_USER_SELECT_INSERT_TABLES = (
    "audit_logs",
    "crm_opportunity_stage_history",
    "crm_service_price_history",
    "crm_package_components",
    "crm_package_addon_configurations",
)

APP_USER_SELECT_INSERT_UPDATE_TABLES = (
    "users",
    "roles",
    "permissions",
    "modules",
    "module_roles",
    "employees",
    "notifications",
    "breakfast_settings",
    "breakfast_reasons",
    "breakfast_non_participation_periods",
    "breakfast_daily_entries",
    "breakfast_temporary_requests",
    "breakfast_fund_requests",
    "breakfast_money_transactions",
    "bms_beverages",
    "bms_beverage_entries",
    "accounts",
    "contacts",
    "leads",
    "lead_communications",
    "crm_lead_nurturing",
    "crm_nurturing_activities",
    "crm_opportunities",
    "crm_consulting_engagements",
    "crm_sample_submissions",
    "crm_sample_tests",
    "crm_testing_charges",
    "crm_product_transactions",
    "crm_idempotency_records",
    "crm_sequences",
    "crm_service_categories",
    "crm_billing_units",
    "crm_reporting_units",
    "crm_sample_types",
    "crm_testing_methods",
    "crm_currencies",
    "crm_tax_configurations",
    "crm_services",
    "crm_packages",
    "crm_package_versions",
    "crm_company_settings",
)

APP_USER_SELECT_INSERT_DELETE_TABLES = (
    "role_permissions",
    "user_roles",
    "module_role_permissions",
)

APP_USER_FULL_DML_TABLES = (
    "user_module_memberships",
    "breakfast_records",
    "breakfast_additional_orders",
    "breakfast_orders",
    "breakfast_order_items",
    "public_holidays",
    "lead_requirement_types",
    "lead_contact_methods",
    "lead_additional_contacts",
    "crm_milestones",
    "crm_tax_rates",
    "crm_service_sample_types",
    "crm_service_testing_methods",
    "crm_service_reporting_parameters",
    "crm_opportunity_quotation_items",
)


def _validated_quoted_schema(bind) -> str:
    target_schema = bind.execute(sa.text("SELECT current_schema()")).scalar_one()
    if not target_schema or not SCHEMA_ALLOW_RE.fullmatch(target_schema):
        raise RuntimeError(
            f"Unsafe or unsupported target schema for SECURITY DEFINER DDL: {target_schema!r}"
        )
    return '"' + target_schema.replace('"', '""') + '"'


def upgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    is_sqlite = bind.dialect.name == "sqlite"
    is_pg = bind.dialect.name == "postgresql"
    tables = inspector.get_table_names()

    # Step 4A: Alter crm_proforma_invoices & extend crm_proforma_invoice_revisions
    if 'crm_proforma_invoices' in tables:
        pi_cols = [c['name'] for c in inspector.get_columns('crm_proforma_invoices')]
        pi_indexes = [ix['name'] for ix in inspector.get_indexes('crm_proforma_invoices')]
        pi_checks = [ck['name'] for ck in inspector.get_check_constraints('crm_proforma_invoices')] if hasattr(inspector, 'get_check_constraints') else []
        pi_fks = inspector.get_foreign_keys('crm_proforma_invoices')

        new_pi_cols = [
            ('is_active', sa.Boolean(), False, sa.false()),
            ('lifecycle_origin', sa.String(length=30), True, None),
            ('issued_at', sa.DateTime(), True, None),
            ('deactivated_at', sa.DateTime(), True, None),
            ('deactivated_by_id', sa.String(length=36), True, None),
        ]
        for col_name, col_type, nullable, default_val in new_pi_cols:
            if col_name not in pi_cols:
                kwargs = {'nullable': nullable}
                if default_val is not None:
                    kwargs['server_default'] = default_val
                op.add_column('crm_proforma_invoices', sa.Column(col_name, col_type, **kwargs))

        # Step 4B: Deterministic Legacy Backfill
        bind.execute(
            sa.text(
                """
                UPDATE crm_proforma_invoices
                SET lifecycle_origin = 'LEGACY',
                    is_active = :active_false,
                    issued_at = COALESCE(issued_at, created_at, CURRENT_TIMESTAMP)
                WHERE lifecycle_origin IS NULL
                """
            ),
            {"active_false": False},
        )

        # Promote at most 1 latest Issued PI per opportunity_id
        issued_rows = bind.execute(
            sa.text(
                """
                SELECT id, opportunity_id
                FROM crm_proforma_invoices
                WHERE status = 'Issued'
                ORDER BY opportunity_id, issued_at DESC, created_at DESC, id DESC
                """
            )
        ).fetchall()
        seen_opps = set()
        for row_id, opp_id in issued_rows:
            if opp_id not in seen_opps:
                seen_opps.add(opp_id)
                bind.execute(
                    sa.text("UPDATE crm_proforma_invoices SET is_active = :active_true WHERE id = :id"),
                    {"active_true": True, "id": row_id},
                )

        if is_sqlite:
            with op.batch_alter_table('crm_proforma_invoices') as batch_op:
                batch_op.alter_column('quotation_id', existing_type=sa.String(length=36), nullable=True)
                batch_op.alter_column('lifecycle_origin', existing_type=sa.String(length=30), nullable=False, server_default='ACTIVATION')
                batch_op.alter_column('issued_at', existing_type=sa.DateTime(), nullable=False)
                if 'ck_crm_pi_lifecycle_origin' not in pi_checks:
                    batch_op.create_check_constraint('ck_crm_pi_lifecycle_origin', "lifecycle_origin IN ('LEGACY', 'ACTIVATION')")
                if 'ck_crm_pi_activation_has_quote' not in pi_checks:
                    batch_op.create_check_constraint('ck_crm_pi_activation_has_quote', "lifecycle_origin <> 'ACTIVATION' OR quotation_id IS NOT NULL")
        else:
            op.alter_column('crm_proforma_invoices', 'quotation_id', existing_type=sa.String(length=36), nullable=True)
            op.alter_column('crm_proforma_invoices', 'lifecycle_origin', existing_type=sa.String(length=30), nullable=False, server_default='ACTIVATION')
            op.alter_column('crm_proforma_invoices', 'issued_at', existing_type=sa.DateTime(), nullable=False)

            # Enforce ON DELETE RESTRICT on quotation_id, opportunity_id, account_id
            fk_targets = {
                'quotation_id': ('crm_opportunity_quotations', 'fk_crm_pi_quotation_restrict'),
                'opportunity_id': ('crm_opportunities', 'fk_crm_pi_opportunity_restrict'),
                'account_id': ('accounts', 'fk_crm_pi_account_restrict'),
            }
            for col_key, (ref_table, new_fk_name) in fk_targets.items():
                for fk in pi_fks:
                    if fk.get('constrained_columns') == [col_key] and fk.get('name'):
                        op.drop_constraint(fk['name'], 'crm_proforma_invoices', type_='foreignkey')
                if ref_table in tables:
                    op.create_foreign_key(
                        new_fk_name,
                        'crm_proforma_invoices',
                        ref_table,
                        [col_key],
                        ['id'],
                        ondelete='RESTRICT',
                    )

            existing_fk_names = [fk['name'] for fk in inspector.get_foreign_keys('crm_proforma_invoices')]
            if 'users' in tables and 'fk_crm_pi_deactivated_by' not in existing_fk_names:
                op.create_foreign_key(
                    'fk_crm_pi_deactivated_by',
                    'crm_proforma_invoices',
                    'users',
                    ['deactivated_by_id'],
                    ['id'],
                    ondelete='SET NULL',
                )

            if 'ck_crm_pi_lifecycle_origin' not in pi_checks:
                op.create_check_constraint(
                    'ck_crm_pi_lifecycle_origin',
                    'crm_proforma_invoices',
                    "lifecycle_origin IN ('LEGACY', 'ACTIVATION')",
                )
            if 'ck_crm_pi_activation_has_quote' not in pi_checks:
                op.create_check_constraint(
                    'ck_crm_pi_activation_has_quote',
                    'crm_proforma_invoices',
                    "lifecycle_origin <> 'ACTIVATION' OR quotation_id IS NOT NULL",
                )

        # Step 4C: Indexes and Partial Unique Indexes
        for ix_name, cols in [
            ('ix_crm_pi_is_active', ['is_active']),
            ('ix_crm_pi_origin', ['lifecycle_origin']),
            ('ix_crm_pi_issued_at', ['issued_at']),
        ]:
            if ix_name not in pi_indexes:
                op.create_index(ix_name, 'crm_proforma_invoices', cols, unique=False)

        if 'uq_crm_pi_quotation_id_activation' not in pi_indexes:
            where_act = sa.text("lifecycle_origin = 'ACTIVATION'")
            op.create_index(
                'uq_crm_pi_quotation_id_activation',
                'crm_proforma_invoices',
                ['quotation_id'],
                unique=True,
                postgresql_where=where_act,
                sqlite_where=where_act,
            )

        if 'uq_crm_pi_one_active_per_opp' not in pi_indexes:
            where_active = sa.text("is_active = true") if is_pg else sa.text("is_active = 1")
            op.create_index(
                'uq_crm_pi_one_active_per_opp',
                'crm_proforma_invoices',
                ['opportunity_id'],
                unique=True,
                postgresql_where=where_active,
                sqlite_where=where_active,
            )

    if 'crm_proforma_invoice_revisions' in tables:
        rev_cols = [c['name'] for c in inspector.get_columns('crm_proforma_invoice_revisions')]
        for col_name, col_type, nullable, default_val in [
            ('reference_name', sa.String(length=255), True, None),
            ('kind_attention_title', sa.String(length=10), True, None),
            ('kind_attention_name', sa.String(length=255), True, None),
            ('address_snapshot', sa.JSON(), True, None),
            ('discount_amount', sa.Numeric(18, 4), False, '0.0'),
            ('financial_snapshot', sa.JSON(), True, None),
        ]:
            if col_name not in rev_cols:
                kwargs = {'nullable': nullable}
                if default_val is not None:
                    kwargs['server_default'] = default_val
                op.add_column('crm_proforma_invoice_revisions', sa.Column(col_name, col_type, **kwargs))

    # Step 4D: PostgreSQL Immutability Triggers, Insert Guard, Provenance, and SECURITY DEFINER Functions
    if is_pg:
        q_schema = _validated_quoted_schema(bind)

        # 1. Quotation INSERT guard + State-aware Quotation & Item Immutability Triggers
        bind.execute(
            sa.text(
                f"""
                CREATE OR REPLACE FUNCTION {q_schema}.fn_trg_quotation_insert_guard()
                RETURNS TRIGGER
                SET search_path = pg_catalog, {q_schema}
                AS $$
                BEGIN
                    IF NEW.status IS DISTINCT FROM 'Draft' OR NEW.is_active IS DISTINCT FROM false THEN
                        RAISE EXCEPTION 'Direct quotation INSERT must use status=Draft and is_active=false'
                            USING ERRCODE = '42501';
                    END IF;
                    IF NEW.activated_at IS NOT NULL
                       OR NEW.activated_by_id IS NOT NULL
                       OR NEW.activation_idempotency_key IS NOT NULL
                       OR NEW.approved_at IS NOT NULL
                       OR NEW.approved_by_id IS NOT NULL
                       OR NEW.deactivated_at IS NOT NULL
                       OR NEW.deactivated_by_id IS NOT NULL
                       OR NEW.deactivation_reason IS NOT NULL
                       OR NEW.address_snapshot IS NOT NULL THEN
                        RAISE EXCEPTION 'Direct quotation INSERT cannot set lifecycle or snapshot metadata'
                            USING ERRCODE = '42501';
                    END IF;
                    IF COALESCE(NEW.amount, 0) <> 0
                       OR COALESCE(NEW.subtotal, 0) <> 0
                       OR COALESCE(NEW.cgst_amount, 0) <> 0
                       OR COALESCE(NEW.sgst_amount, 0) <> 0
                       OR COALESCE(NEW.igst_amount, 0) <> 0
                       OR COALESCE(NEW.total_tax, 0) <> 0
                       OR COALESCE(NEW.discount_amount, 0) <> 0 THEN
                        RAISE EXCEPTION 'Direct quotation INSERT must initialize all financial totals to 0.00'
                            USING ERRCODE = '42501';
                    END IF;
                    RETURN NEW;
                END;
                $$ LANGUAGE plpgsql;

                REVOKE ALL ON FUNCTION {q_schema}.fn_trg_quotation_insert_guard() FROM PUBLIC;

                DROP TRIGGER IF EXISTS trg_quotation_insert_guard ON {q_schema}."crm_opportunity_quotations";
                CREATE TRIGGER trg_quotation_insert_guard
                BEFORE INSERT ON {q_schema}."crm_opportunity_quotations"
                FOR EACH ROW EXECUTE FUNCTION {q_schema}.fn_trg_quotation_insert_guard();
                """
            )
        )

        # 2. Quotation UPDATE/DELETE Immutability Trigger
        bind.execute(
            sa.text(
                f"""
                CREATE OR REPLACE FUNCTION {q_schema}.fn_trg_quotation_immutable()
                RETURNS TRIGGER
                SET search_path = pg_catalog, {q_schema}
                AS $$
                DECLARE
                    v_has_app_role BOOLEAN;
                BEGIN
                    IF TG_OP = 'DELETE' THEN
                        IF OLD.status IS DISTINCT FROM 'Draft' THEN
                            RAISE EXCEPTION 'Cannot delete non-Draft quotation id=% (status=%)', OLD.id, OLD.status
                                USING ERRCODE = '42501';
                        END IF;
                        RETURN OLD;
                    END IF;

                    SELECT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'revy_app_user')
                    INTO v_has_app_role;

                    IF OLD.status = 'Draft' AND NEW.status = 'Draft' THEN
                        IF NEW.id IS DISTINCT FROM OLD.id
                           OR NEW.quotation_number IS DISTINCT FROM OLD.quotation_number
                           OR NEW.opportunity_id IS DISTINCT FROM OLD.opportunity_id
                           OR NEW.revision_number IS DISTINCT FROM OLD.revision_number
                           OR NEW.parent_version_id IS DISTINCT FROM OLD.parent_version_id
                           OR NEW.created_at IS DISTINCT FROM OLD.created_at
                           OR NEW.created_by_id IS DISTINCT FROM OLD.created_by_id
                           OR NEW.is_active IS DISTINCT FROM false
                           OR NEW.activated_at IS NOT NULL
                           OR NEW.activated_by_id IS NOT NULL
                           OR NEW.activation_idempotency_key IS NOT NULL
                           OR NEW.deactivated_at IS NOT NULL
                           OR NEW.deactivated_by_id IS NOT NULL
                           OR NEW.deactivation_reason IS NOT NULL
                           OR NEW.address_snapshot IS NOT NULL
                           OR COALESCE(NEW.cgst_amount, 0) <> 0
                           OR COALESCE(NEW.sgst_amount, 0) <> 0
                           OR COALESCE(NEW.igst_amount, 0) <> 0
                           OR COALESCE(NEW.total_tax, 0) <> 0
                           OR COALESCE(NEW.discount_amount, 0) <> 0 THEN
                            RAISE EXCEPTION 'Draft quotation cannot modify immutable identity, tax, snapshot, or lifecycle fields'
                                USING ERRCODE = '42501';
                        END IF;
                        RETURN NEW;
                    END IF;

                    IF OLD.status = 'Draft' AND NEW.status = 'Activated' THEN
                        IF v_has_app_role AND current_user = 'revy_app_user' THEN
                            RAISE EXCEPTION 'Direct quotation activation prohibited for revy_app_user; use fn_activate_quotation'
                                USING ERRCODE = '42501';
                        END IF;
                        IF OLD.is_active IS DISTINCT FROM false
                           OR NEW.is_active IS DISTINCT FROM true
                           OR NEW.activated_at IS NULL
                           OR NEW.activation_idempotency_key IS NULL
                           OR NEW.id IS DISTINCT FROM OLD.id
                           OR NEW.quotation_number IS DISTINCT FROM OLD.quotation_number
                           OR NEW.opportunity_id IS DISTINCT FROM OLD.opportunity_id
                           OR NEW.revision_number IS DISTINCT FROM OLD.revision_number
                           OR NEW.parent_version_id IS DISTINCT FROM OLD.parent_version_id
                           OR NEW.created_at IS DISTINCT FROM OLD.created_at
                           OR NEW.created_by_id IS DISTINCT FROM OLD.created_by_id THEN
                            RAISE EXCEPTION 'Invalid Draft -> Activated transition on quotation id=%', OLD.id
                                USING ERRCODE = '42501';
                        END IF;
                        RETURN NEW;
                    END IF;

                    IF OLD.status = 'Activated' AND NEW.status = 'Deactivated' THEN
                        IF v_has_app_role AND current_user = 'revy_app_user' THEN
                            RAISE EXCEPTION 'Direct quotation deactivation prohibited for revy_app_user; use fn_deactivate_quotation'
                                USING ERRCODE = '42501';
                        END IF;
                        IF OLD.is_active IS DISTINCT FROM true
                           OR NEW.is_active IS DISTINCT FROM false
                           OR NEW.deactivated_at IS NULL
                           OR NEW.id IS DISTINCT FROM OLD.id
                           OR NEW.quotation_number IS DISTINCT FROM OLD.quotation_number
                           OR NEW.opportunity_id IS DISTINCT FROM OLD.opportunity_id
                           OR NEW.revision_number IS DISTINCT FROM OLD.revision_number
                           OR NEW.version IS DISTINCT FROM OLD.version
                           OR NEW.parent_version_id IS DISTINCT FROM OLD.parent_version_id
                           OR NEW.reference_name IS DISTINCT FROM OLD.reference_name
                           OR NEW.title IS DISTINCT FROM OLD.title
                           OR NEW.selected_address_type IS DISTINCT FROM OLD.selected_address_type
                           OR NEW.address_snapshot::text IS DISTINCT FROM OLD.address_snapshot::text
                           OR NEW.kind_attention_title IS DISTINCT FROM OLD.kind_attention_title
                           OR NEW.kind_attention_name IS DISTINCT FROM OLD.kind_attention_name
                           OR NEW.subtotal IS DISTINCT FROM OLD.subtotal
                           OR NEW.discount_amount IS DISTINCT FROM OLD.discount_amount
                           OR NEW.tax_type IS DISTINCT FROM OLD.tax_type
                           OR NEW.tax_configuration_id IS DISTINCT FROM OLD.tax_configuration_id
                           OR NEW.cgst_amount IS DISTINCT FROM OLD.cgst_amount
                           OR NEW.sgst_amount IS DISTINCT FROM OLD.sgst_amount
                           OR NEW.igst_amount IS DISTINCT FROM OLD.igst_amount
                           OR NEW.total_tax IS DISTINCT FROM OLD.total_tax
                           OR NEW.amount IS DISTINCT FROM OLD.amount
                           OR NEW.currency IS DISTINCT FROM OLD.currency
                           OR NEW.quotation_date IS DISTINCT FROM OLD.quotation_date
                           OR NEW.valid_until_date IS DISTINCT FROM OLD.valid_until_date
                           OR NEW.terms_and_conditions IS DISTINCT FROM OLD.terms_and_conditions
                           OR NEW.notes IS DISTINCT FROM OLD.notes
                           OR NEW.activated_at IS DISTINCT FROM OLD.activated_at
                           OR NEW.activated_by_id IS DISTINCT FROM OLD.activated_by_id
                           OR NEW.activation_idempotency_key IS DISTINCT FROM OLD.activation_idempotency_key
                           OR NEW.created_at IS DISTINCT FROM OLD.created_at
                           OR NEW.created_by_id IS DISTINCT FROM OLD.created_by_id THEN
                            RAISE EXCEPTION 'Activated -> Deactivated transition may only change deactivation metadata'
                                USING ERRCODE = '42501';
                        END IF;
                        RETURN NEW;
                    END IF;

                    RAISE EXCEPTION 'Quotation id=% is immutable in status=% (attempted transition to %)', OLD.id, OLD.status, NEW.status
                        USING ERRCODE = '42501';
                END;
                $$ LANGUAGE plpgsql;

                REVOKE ALL ON FUNCTION {q_schema}.fn_trg_quotation_immutable() FROM PUBLIC;

                DROP TRIGGER IF EXISTS trg_quotation_immutable ON {q_schema}."crm_opportunity_quotations";
                CREATE TRIGGER trg_quotation_immutable
                BEFORE UPDATE OR DELETE ON {q_schema}."crm_opportunity_quotations"
                FOR EACH ROW EXECUTE FUNCTION {q_schema}.fn_trg_quotation_immutable();
                """
            )
        )

        # 3. Quotation Items Immutability Trigger
        bind.execute(
            sa.text(
                f"""
                CREATE OR REPLACE FUNCTION {q_schema}.fn_trg_quotation_item_immutable()
                RETURNS TRIGGER
                SET search_path = pg_catalog, {q_schema}
                AS $$
                DECLARE
                    v_qid VARCHAR(36);
                    v_status VARCHAR(50);
                BEGIN
                    v_qid := CASE WHEN TG_OP = 'DELETE' THEN OLD.quotation_id ELSE NEW.quotation_id END;
                    SELECT status INTO v_status FROM {q_schema}."crm_opportunity_quotations" WHERE id = v_qid;
                    IF v_status IS DISTINCT FROM 'Draft' THEN
                        RAISE EXCEPTION 'Quotation items are immutable when quotation status=% (id=%)', v_status, v_qid
                            USING ERRCODE = '42501';
                    END IF;
                    RETURN CASE WHEN TG_OP = 'DELETE' THEN OLD ELSE NEW END;
                END;
                $$ LANGUAGE plpgsql;

                REVOKE ALL ON FUNCTION {q_schema}.fn_trg_quotation_item_immutable() FROM PUBLIC;

                DROP TRIGGER IF EXISTS trg_quotation_item_immutable ON {q_schema}."crm_opportunity_quotation_items";
                CREATE TRIGGER trg_quotation_item_immutable
                BEFORE INSERT OR UPDATE OR DELETE ON {q_schema}."crm_opportunity_quotation_items"
                FOR EACH ROW EXECUTE FUNCTION {q_schema}.fn_trg_quotation_item_immutable();
                """
            )
        )

        # 4. Proforma Invoice Master, Revision, Item Immutability Triggers
        bind.execute(
            sa.text(
                f"""
                CREATE OR REPLACE FUNCTION {q_schema}.fn_trg_pi_master_immutable()
                RETURNS TRIGGER
                SET search_path = pg_catalog, {q_schema}
                AS $$
                DECLARE
                    v_has_app_role BOOLEAN;
                BEGIN
                    IF TG_OP = 'DELETE' THEN
                        RAISE EXCEPTION 'Proforma invoices cannot be deleted (id=%)', OLD.id
                            USING ERRCODE = '42501';
                    END IF;

                    SELECT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'revy_app_user')
                    INTO v_has_app_role;
                    IF v_has_app_role AND current_user = 'revy_app_user' THEN
                        RAISE EXCEPTION 'Direct UPDATE on crm_proforma_invoices prohibited for revy_app_user'
                            USING ERRCODE = '42501';
                    END IF;

                    IF OLD.is_active IS NOT DISTINCT FROM true
                       AND NEW.is_active IS NOT DISTINCT FROM false
                       AND NEW.id IS NOT DISTINCT FROM OLD.id
                       AND NEW.pi_number IS NOT DISTINCT FROM OLD.pi_number
                       AND NEW.opportunity_id IS NOT DISTINCT FROM OLD.opportunity_id
                       AND NEW.quotation_id IS NOT DISTINCT FROM OLD.quotation_id
                       AND NEW.account_id IS NOT DISTINCT FROM OLD.account_id
                       AND NEW.current_revision_number IS NOT DISTINCT FROM OLD.current_revision_number
                       AND NEW.financial_year IS NOT DISTINCT FROM OLD.financial_year
                       AND NEW.status IS NOT DISTINCT FROM OLD.status
                       AND NEW.lifecycle_origin IS NOT DISTINCT FROM OLD.lifecycle_origin
                       AND NEW.issued_at IS NOT DISTINCT FROM OLD.issued_at
                       AND NEW.created_by_id IS NOT DISTINCT FROM OLD.created_by_id
                       AND NEW.created_at IS NOT DISTINCT FROM OLD.created_at THEN
                        RETURN NEW;
                    END IF;

                    RAISE EXCEPTION 'Proforma invoice master fields are immutable (id=%)', OLD.id
                        USING ERRCODE = '42501';
                END;
                $$ LANGUAGE plpgsql;

                REVOKE ALL ON FUNCTION {q_schema}.fn_trg_pi_master_immutable() FROM PUBLIC;

                DROP TRIGGER IF EXISTS trg_pi_master_immutable ON {q_schema}."crm_proforma_invoices";
                CREATE TRIGGER trg_pi_master_immutable
                BEFORE UPDATE OR DELETE ON {q_schema}."crm_proforma_invoices"
                FOR EACH ROW EXECUTE FUNCTION {q_schema}.fn_trg_pi_master_immutable();

                CREATE OR REPLACE FUNCTION {q_schema}.fn_trg_pi_revision_immutable()
                RETURNS TRIGGER
                SET search_path = pg_catalog, {q_schema}
                AS $$
                BEGIN
                    RAISE EXCEPTION 'crm_proforma_invoice_revisions is append-only; % prohibited on id=%', TG_OP, OLD.id
                        USING ERRCODE = '42501';
                END;
                $$ LANGUAGE plpgsql;

                REVOKE ALL ON FUNCTION {q_schema}.fn_trg_pi_revision_immutable() FROM PUBLIC;

                DROP TRIGGER IF EXISTS trg_pi_revision_immutable ON {q_schema}."crm_proforma_invoice_revisions";
                CREATE TRIGGER trg_pi_revision_immutable
                BEFORE UPDATE OR DELETE ON {q_schema}."crm_proforma_invoice_revisions"
                FOR EACH ROW EXECUTE FUNCTION {q_schema}.fn_trg_pi_revision_immutable();

                CREATE OR REPLACE FUNCTION {q_schema}.fn_trg_pi_item_immutable()
                RETURNS TRIGGER
                SET search_path = pg_catalog, {q_schema}
                AS $$
                BEGIN
                    RAISE EXCEPTION 'crm_proforma_invoice_items is append-only; % prohibited on id=%', TG_OP, OLD.id
                        USING ERRCODE = '42501';
                END;
                $$ LANGUAGE plpgsql;

                REVOKE ALL ON FUNCTION {q_schema}.fn_trg_pi_item_immutable() FROM PUBLIC;

                DROP TRIGGER IF EXISTS trg_pi_item_immutable ON {q_schema}."crm_proforma_invoice_items";
                CREATE TRIGGER trg_pi_item_immutable
                BEFORE UPDATE OR DELETE ON {q_schema}."crm_proforma_invoice_items"
                FOR EACH ROW EXECUTE FUNCTION {q_schema}.fn_trg_pi_item_immutable();
                """
            )
        )

        # 5. Audit Log Provenance Guard & Deferred Quotation Transition Integrity Trigger
        bind.execute(
            sa.text(
                f"""
                CREATE OR REPLACE FUNCTION {q_schema}.fn_trg_audit_logs_provenance()
                RETURNS TRIGGER
                SET search_path = pg_catalog, {q_schema}
                AS $$
                DECLARE
                    v_has_app_role BOOLEAN;
                BEGIN
                    SELECT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'revy_app_user')
                    INTO v_has_app_role;
                    IF v_has_app_role AND current_user = 'revy_app_user' THEN
                        IF NEW.action IN (
                            'CRM_QUOTATION_ACTIVATED',
                            'CRM_QUOTATION_DEACTIVATED',
                            'CRM_PROFORMA_INVOICE_DEACTIVATED',
                            'CRM_ORPHANED_PI_RECONCILED_DEACTIVATED'
                        ) THEN
                            RAISE EXCEPTION 'Critical lifecycle audit action % must originate from SECURITY DEFINER function', NEW.action
                                USING ERRCODE = '42501';
                        END IF;
                    END IF;
                    RETURN NEW;
                END;
                $$ LANGUAGE plpgsql;

                REVOKE ALL ON FUNCTION {q_schema}.fn_trg_audit_logs_provenance() FROM PUBLIC;

                DROP TRIGGER IF EXISTS trg_audit_logs_provenance ON {q_schema}."audit_logs";
                CREATE TRIGGER trg_audit_logs_provenance
                BEFORE INSERT ON {q_schema}."audit_logs"
                FOR EACH ROW EXECUTE FUNCTION {q_schema}.fn_trg_audit_logs_provenance();

                CREATE OR REPLACE FUNCTION {q_schema}.fn_trg_quotation_transition_integrity()
                RETURNS TRIGGER
                SET search_path = pg_catalog, {q_schema}
                AS $$
                BEGIN
                    IF OLD.status = 'Draft' AND NEW.status = 'Activated' THEN
                        IF NOT EXISTS (
                            SELECT 1 FROM {q_schema}."crm_proforma_invoices" pi
                            WHERE pi.quotation_id = NEW.id
                              AND pi.lifecycle_origin = 'ACTIVATION'
                        ) THEN
                            RAISE EXCEPTION 'Activation transition integrity failure: missing ACTIVATION PI for quotation id=%', NEW.id
                                USING ERRCODE = '42501';
                        END IF;
                        IF NOT EXISTS (
                            SELECT 1 FROM {q_schema}."audit_logs" a
                            WHERE a.target_record_id = NEW.id
                              AND a.action = 'CRM_QUOTATION_ACTIVATED'
                        ) THEN
                            RAISE EXCEPTION 'Activation transition integrity failure: missing CRM_QUOTATION_ACTIVATED audit for quotation id=%', NEW.id
                                USING ERRCODE = '42501';
                        END IF;
                    ELSIF OLD.status = 'Activated' AND NEW.status = 'Deactivated' THEN
                        IF EXISTS (
                            SELECT 1 FROM {q_schema}."crm_proforma_invoices" pi
                            WHERE pi.quotation_id = NEW.id
                              AND pi.is_active = true
                        ) THEN
                            RAISE EXCEPTION 'Deactivation transition integrity failure: active PI remains for quotation id=%', NEW.id
                                USING ERRCODE = '42501';
                        END IF;
                        IF NOT EXISTS (
                            SELECT 1 FROM {q_schema}."audit_logs" a
                            WHERE a.target_record_id = NEW.id
                              AND a.action = 'CRM_QUOTATION_DEACTIVATED'
                        ) THEN
                            RAISE EXCEPTION 'Deactivation transition integrity failure: missing CRM_QUOTATION_DEACTIVATED audit for quotation id=%', NEW.id
                                USING ERRCODE = '42501';
                        END IF;
                    END IF;
                    RETURN NULL;
                END;
                $$ LANGUAGE plpgsql;

                REVOKE ALL ON FUNCTION {q_schema}.fn_trg_quotation_transition_integrity() FROM PUBLIC;

                DROP TRIGGER IF EXISTS trg_quotation_transition_integrity ON {q_schema}."crm_opportunity_quotations";
                CREATE CONSTRAINT TRIGGER trg_quotation_transition_integrity
                AFTER UPDATE ON {q_schema}."crm_opportunity_quotations"
                DEFERRABLE INITIALLY DEFERRED
                FOR EACH ROW EXECUTE FUNCTION {q_schema}.fn_trg_quotation_transition_integrity();
                """
            )
        )

        # 6. SECURITY DEFINER Controlled Lifecycle Functions (locked SET search_path = pg_catalog, {q_schema})
        bind.execute(
            sa.text(
                f"""
                CREATE OR REPLACE FUNCTION {q_schema}.fn_activate_quotation(
                    p_quotation_id VARCHAR,
                    p_actor_user_id VARCHAR,
                    p_actor_employee_id VARCHAR,
                    p_actor_name VARCHAR,
                    p_role_used VARCHAR,
                    p_idempotency_key VARCHAR,
                    p_subtotal NUMERIC,
                    p_discount_amount NUMERIC,
                    p_tax_type VARCHAR,
                    p_tax_configuration_id VARCHAR,
                    p_cgst_rate NUMERIC,
                    p_cgst_amount NUMERIC,
                    p_sgst_rate NUMERIC,
                    p_sgst_amount NUMERIC,
                    p_igst_rate NUMERIC,
                    p_igst_amount NUMERIC,
                    p_total_tax NUMERIC,
                    p_grand_total NUMERIC,
                    p_address_snapshot JSON,
                    p_pi_id VARCHAR,
                    p_pi_number VARCHAR,
                    p_pi_revision_id VARCHAR,
                    p_pi_date DATE,
                    p_financial_year VARCHAR,
                    p_company_snapshot JSON,
                    p_customer_snapshot JSON,
                    p_terms_snapshot JSON,
                    p_financial_snapshot JSON,
                    p_pi_items_json JSONB,
                    p_audit_id VARCHAR,
                    p_audit_details TEXT,
                    p_audit_reason TEXT DEFAULT NULL,
                    p_pi_notes TEXT DEFAULT NULL
                )
                RETURNS VARCHAR
                LANGUAGE plpgsql
                SECURITY DEFINER
                SET search_path = pg_catalog, {q_schema}
                AS $$
                DECLARE
                    v_quote {q_schema}."crm_opportunity_quotations"%ROWTYPE;
                    v_now TIMESTAMPTZ := pg_catalog.now();
                    v_item JSONB;
                    v_item_count INTEGER;
                BEGIN
                    IF p_quotation_id IS NULL OR p_idempotency_key IS NULL OR p_pi_id IS NULL OR p_pi_number IS NULL OR p_pi_revision_id IS NULL THEN
                        RAISE EXCEPTION 'Missing mandatory activation parameter' USING ERRCODE = '42501';
                    END IF;
                    IF p_address_snapshot IS NULL THEN
                        RAISE EXCEPTION 'Missing address_snapshot for quotation activation' USING ERRCODE = '42501';
                    END IF;

                    SELECT * INTO v_quote
                    FROM {q_schema}."crm_opportunity_quotations"
                    WHERE id = p_quotation_id
                    FOR UPDATE;

                    IF NOT FOUND THEN
                        RAISE EXCEPTION 'Quotation % not found', p_quotation_id USING ERRCODE = 'P0002';
                    END IF;

                    PERFORM 1 FROM {q_schema}."crm_opportunities"
                    WHERE id = v_quote.opportunity_id
                    FOR UPDATE;

                    IF v_quote.status = 'Activated' AND v_quote.activation_idempotency_key = p_idempotency_key THEN
                        RETURN p_pi_id;
                    END IF;

                    IF v_quote.status IS DISTINCT FROM 'Draft' OR v_quote.is_active IS DISTINCT FROM false THEN
                        RAISE EXCEPTION 'Quotation % is not in Draft state (status=%)', p_quotation_id, v_quote.status
                            USING ERRCODE = '42501';
                    END IF;

                    IF EXISTS (
                        SELECT 1 FROM {q_schema}."crm_opportunity_quotations" q
                        WHERE q.opportunity_id = v_quote.opportunity_id AND q.is_active = true
                    ) THEN
                        RAISE EXCEPTION 'ACTIVE_QUOTATION_EXISTS: Another quotation is active on opportunity %', v_quote.opportunity_id
                            USING ERRCODE = '23505';
                    END IF;

                    IF EXISTS (
                        SELECT 1 FROM {q_schema}."crm_proforma_invoices" pi
                        WHERE pi.opportunity_id = v_quote.opportunity_id AND pi.is_active = true
                    ) THEN
                        RAISE EXCEPTION 'ACTIVE_PI_EXISTS: Another PI is active on opportunity %', v_quote.opportunity_id
                            USING ERRCODE = '23505';
                    END IF;

                    SELECT pg_catalog.count(*) INTO v_item_count
                    FROM {q_schema}."crm_opportunity_quotation_items"
                    WHERE quotation_id = p_quotation_id;
                    IF v_item_count < 1 THEN
                        RAISE EXCEPTION 'Quotation % must have at least 1 line item before activation', p_quotation_id
                            USING ERRCODE = '42501';
                    END IF;

                    UPDATE {q_schema}."crm_opportunity_quotations"
                    SET status = 'Activated',
                        is_active = true,
                        subtotal = p_subtotal,
                        discount_amount = p_discount_amount,
                        tax_type = p_tax_type,
                        tax_configuration_id = p_tax_configuration_id,
                        cgst_amount = p_cgst_amount,
                        sgst_amount = p_sgst_amount,
                        igst_amount = p_igst_amount,
                        total_tax = p_total_tax,
                        amount = p_grand_total,
                        address_snapshot = p_address_snapshot,
                        activated_at = v_now,
                        activated_by_id = p_actor_user_id,
                        activation_idempotency_key = p_idempotency_key,
                        updated_at = v_now,
                        updated_by_id = p_actor_user_id
                    WHERE id = p_quotation_id;

                    INSERT INTO {q_schema}."crm_proforma_invoices" (
                        id, pi_number, opportunity_id, quotation_id, account_id,
                        current_revision_number, financial_year, status, is_active,
                        lifecycle_origin, issued_at, created_by_id, created_at, updated_at
                    )
                    SELECT
                        p_pi_id, p_pi_number, o.id, p_quotation_id, o.account_id,
                        1, p_financial_year, 'Issued', true,
                        'ACTIVATION', v_now, p_actor_user_id, v_now, v_now
                    FROM {q_schema}."crm_opportunities" o
                    WHERE o.id = v_quote.opportunity_id;

                    INSERT INTO {q_schema}."crm_proforma_invoice_revisions" (
                        id, proforma_invoice_id, revision_number, pi_number, pi_date,
                        financial_year, status, reference_note, reference_name,
                        kind_attention_title, kind_attention_name, address_snapshot,
                        currency, subtotal, discount_amount, tax_type, tax_configuration_id,
                        cgst_rate, cgst_amount, sgst_rate, sgst_amount, igst_rate, igst_amount,
                        total_tax, grand_total, company_snapshot, customer_snapshot,
                        terms_snapshot, financial_snapshot, notes, created_by_id, created_at
                    ) VALUES (
                        p_pi_revision_id, p_pi_id, 1, p_pi_number, p_pi_date,
                        p_financial_year, 'Issued', v_quote.reference_name, v_quote.reference_name,
                        v_quote.kind_attention_title, v_quote.kind_attention_name, p_address_snapshot,
                        v_quote.currency, p_subtotal, p_discount_amount, p_tax_type, p_tax_configuration_id,
                        p_cgst_rate, p_cgst_amount, p_sgst_rate, p_sgst_amount, p_igst_rate, p_igst_amount,
                        p_total_tax, p_grand_total, p_company_snapshot, p_customer_snapshot,
                        p_terms_snapshot, p_financial_snapshot, p_pi_notes, p_actor_user_id, v_now
                    );

                    FOR v_item IN SELECT * FROM pg_catalog.jsonb_array_elements(COALESCE(p_pi_items_json, '[]'::jsonb))
                    LOOP
                        INSERT INTO {q_schema}."crm_proforma_invoice_items" (
                            id, revision_id, sr_no, item_type, service_id, package_id,
                            item_code, item_name, description, quantity, unit, rate, amount, notes, created_at
                        ) VALUES (
                            v_item->>'id',
                            p_pi_revision_id,
                            (v_item->>'sr_no')::INTEGER,
                            COALESCE(v_item->>'item_type', 'SERVICE'),
                            NULLIF(v_item->>'service_id', ''),
                            NULLIF(v_item->>'package_id', ''),
                            v_item->>'item_code',
                            v_item->>'item_name',
                            v_item->>'description',
                            (v_item->>'quantity')::NUMERIC(18,4),
                            v_item->>'unit',
                            (v_item->>'rate')::NUMERIC(18,4),
                            (v_item->>'amount')::NUMERIC(18,4),
                            v_item->>'notes',
                            v_now
                        );
                    END LOOP;

                    INSERT INTO {q_schema}."audit_logs" (
                        id, audit_id, application, action, actor_user_id,
                        performed_by_employee_id, performed_by_name, role_used,
                        entity_type, target_record_id, version_reference, reason,
                        details, timestamp, created_at
                    ) VALUES (
                        p_audit_id, p_audit_id, 'CRM', 'CRM_QUOTATION_ACTIVATED', p_actor_user_id,
                        p_actor_employee_id, p_actor_name, p_role_used,
                        'QUOTATION', p_quotation_id, v_quote.quotation_number || ' ' || v_quote.version, p_audit_reason,
                        p_audit_details, v_now, v_now
                    );

                    RETURN p_pi_id;
                END;
                $$;

                CREATE OR REPLACE FUNCTION {q_schema}.fn_deactivate_quotation(
                    p_quotation_id VARCHAR,
                    p_actor_user_id VARCHAR,
                    p_actor_employee_id VARCHAR,
                    p_actor_name VARCHAR,
                    p_role_used VARCHAR,
                    p_reason TEXT,
                    p_quote_audit_id VARCHAR,
                    p_pi_audit_id VARCHAR DEFAULT NULL
                )
                RETURNS VARCHAR
                LANGUAGE plpgsql
                SECURITY DEFINER
                SET search_path = pg_catalog, {q_schema}
                AS $$
                DECLARE
                    v_quote {q_schema}."crm_opportunity_quotations"%ROWTYPE;
                    v_pi {q_schema}."crm_proforma_invoices"%ROWTYPE;
                    v_now TIMESTAMPTZ := pg_catalog.now();
                    v_reason TEXT := COALESCE(NULLIF(pg_catalog.btrim(p_reason), ''), 'Deactivated by user');
                BEGIN
                    SELECT * INTO v_quote
                    FROM {q_schema}."crm_opportunity_quotations"
                    WHERE id = p_quotation_id
                    FOR UPDATE;

                    IF NOT FOUND THEN
                        RAISE EXCEPTION 'Quotation % not found', p_quotation_id USING ERRCODE = 'P0002';
                    END IF;
                    IF v_quote.status IS DISTINCT FROM 'Activated' OR v_quote.is_active IS DISTINCT FROM true THEN
                        RAISE EXCEPTION 'Quotation % is not Activated', p_quotation_id USING ERRCODE = '42501';
                    END IF;

                    UPDATE {q_schema}."crm_opportunity_quotations"
                    SET status = 'Deactivated',
                        is_active = false,
                        deactivated_at = v_now,
                        deactivated_by_id = p_actor_user_id,
                        deactivation_reason = v_reason,
                        updated_at = v_now,
                        updated_by_id = p_actor_user_id
                    WHERE id = p_quotation_id;

                    SELECT * INTO v_pi
                    FROM {q_schema}."crm_proforma_invoices"
                    WHERE quotation_id = p_quotation_id AND is_active = true
                    FOR UPDATE;

                    IF FOUND THEN
                        UPDATE {q_schema}."crm_proforma_invoices"
                        SET is_active = false,
                            deactivated_at = v_now,
                            deactivated_by_id = p_actor_user_id,
                            updated_at = v_now
                        WHERE id = v_pi.id;

                        IF p_pi_audit_id IS NOT NULL THEN
                            INSERT INTO {q_schema}."audit_logs" (
                                id, audit_id, application, action, actor_user_id,
                                performed_by_employee_id, performed_by_name, role_used,
                                entity_type, target_record_id, version_reference, reason,
                                details, timestamp, created_at
                            ) VALUES (
                                p_pi_audit_id, p_pi_audit_id, 'CRM', 'CRM_PROFORMA_INVOICE_DEACTIVATED', p_actor_user_id,
                                p_actor_employee_id, p_actor_name, p_role_used,
                                'PROFORMA_INVOICE', v_pi.id, v_pi.pi_number, v_reason,
                                'Deactivated PI ' || v_pi.pi_number || ' with quotation ' || v_quote.quotation_number,
                                v_now, v_now
                            );
                        END IF;
                    END IF;

                    INSERT INTO {q_schema}."audit_logs" (
                        id, audit_id, application, action, actor_user_id,
                        performed_by_employee_id, performed_by_name, role_used,
                        entity_type, target_record_id, version_reference, reason,
                        details, timestamp, created_at
                    ) VALUES (
                        p_quote_audit_id, p_quote_audit_id, 'CRM', 'CRM_QUOTATION_DEACTIVATED', p_actor_user_id,
                        p_actor_employee_id, p_actor_name, p_role_used,
                        'QUOTATION', p_quotation_id, v_quote.quotation_number || ' ' || v_quote.version, v_reason,
                        'Deactivated quotation ' || v_quote.quotation_number || ' ' || v_quote.version,
                        v_now, v_now
                    );

                    RETURN v_pi.id;
                END;
                $$;

                CREATE OR REPLACE FUNCTION {q_schema}.fn_reconcile_deactivate_pi(
                    p_pi_id VARCHAR,
                    p_actor_user_id VARCHAR,
                    p_actor_employee_id VARCHAR,
                    p_actor_name VARCHAR,
                    p_role_used VARCHAR,
                    p_reason TEXT,
                    p_audit_id VARCHAR
                )
                RETURNS VARCHAR
                LANGUAGE plpgsql
                SECURITY DEFINER
                SET search_path = pg_catalog, {q_schema}
                AS $$
                DECLARE
                    v_pi {q_schema}."crm_proforma_invoices"%ROWTYPE;
                    v_q_status VARCHAR(50);
                    v_q_active BOOLEAN;
                    v_now TIMESTAMPTZ := pg_catalog.now();
                    v_reason TEXT := pg_catalog.btrim(COALESCE(p_reason, ''));
                BEGIN
                    IF v_reason = '' THEN
                        RAISE EXCEPTION 'REASON_REQUIRED: Mandatory reason required to reconcile orphaned PI' USING ERRCODE = '42501';
                    END IF;

                    SELECT * INTO v_pi
                    FROM {q_schema}."crm_proforma_invoices"
                    WHERE id = p_pi_id
                    FOR UPDATE;

                    IF NOT FOUND THEN
                        RAISE EXCEPTION 'PI % not found', p_pi_id USING ERRCODE = 'P0002';
                    END IF;
                    IF v_pi.is_active IS DISTINCT FROM true THEN
                        RAISE EXCEPTION 'PI % is already inactive', p_pi_id USING ERRCODE = '42501';
                    END IF;

                    IF v_pi.quotation_id IS NOT NULL THEN
                        SELECT status, is_active INTO v_q_status, v_q_active
                        FROM {q_schema}."crm_opportunity_quotations"
                        WHERE id = v_pi.quotation_id;
                        IF v_q_status = 'Activated' AND v_q_active = true THEN
                            RAISE EXCEPTION 'LINKED_QUOTATION_IS_ACTIVE: Use quotation deactivation instead' USING ERRCODE = '42501';
                        END IF;
                    END IF;

                    UPDATE {q_schema}."crm_proforma_invoices"
                    SET is_active = false,
                        deactivated_at = v_now,
                        deactivated_by_id = p_actor_user_id,
                        updated_at = v_now
                    WHERE id = p_pi_id;

                    INSERT INTO {q_schema}."audit_logs" (
                        id, audit_id, application, action, actor_user_id,
                        performed_by_employee_id, performed_by_name, role_used,
                        entity_type, target_record_id, version_reference, reason,
                        details, timestamp, created_at
                    ) VALUES (
                        p_audit_id, p_audit_id, 'CRM', 'CRM_ORPHANED_PI_RECONCILED_DEACTIVATED', p_actor_user_id,
                        p_actor_employee_id, p_actor_name, p_role_used,
                        'PROFORMA_INVOICE', p_pi_id, v_pi.pi_number, v_reason,
                        'Orphaned/legacy active PI reconciled inactive: ' || v_pi.pi_number,
                        v_now, v_now
                    );

                    RETURN p_pi_id;
                END;
                $$;

                REVOKE ALL ON FUNCTION {q_schema}.fn_activate_quotation(
                    VARCHAR, VARCHAR, VARCHAR, VARCHAR, VARCHAR, VARCHAR,
                    NUMERIC, NUMERIC, VARCHAR, VARCHAR,
                    NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC,
                    JSON, VARCHAR, VARCHAR, VARCHAR, DATE, VARCHAR,
                    JSON, JSON, JSON, JSON, JSONB, VARCHAR, TEXT, TEXT, TEXT
                ) FROM PUBLIC;
                REVOKE ALL ON FUNCTION {q_schema}.fn_deactivate_quotation(VARCHAR, VARCHAR, VARCHAR, VARCHAR, VARCHAR, TEXT, VARCHAR, VARCHAR) FROM PUBLIC;
                REVOKE ALL ON FUNCTION {q_schema}.fn_reconcile_deactivate_pi(VARCHAR, VARCHAR, VARCHAR, VARCHAR, VARCHAR, TEXT, VARCHAR) FROM PUBLIC;
                """
            )
        )

        # 7. Conditional Ownership & Least-Privilege Role Matrix (when roles exist)
        select_only_sql = ", ".join(f"'{t}'" for t in APP_USER_SELECT_ONLY_TABLES)
        sel_ins_sql = ", ".join(f"'{t}'" for t in APP_USER_SELECT_INSERT_TABLES)
        sel_ins_upd_sql = ", ".join(f"'{t}'" for t in APP_USER_SELECT_INSERT_UPDATE_TABLES)
        sel_ins_del_sql = ", ".join(f"'{t}'" for t in APP_USER_SELECT_INSERT_DELETE_TABLES)
        full_dml_sql = ", ".join(f"'{t}'" for t in APP_USER_FULL_DML_TABLES)

        bind.execute(
            sa.text(
                f"""
                DO $$
                DECLARE
                    v_tbl TEXT;
                BEGIN
                    IF EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'revy_migration_owner') THEN
                        ALTER FUNCTION {q_schema}.fn_activate_quotation(
                            VARCHAR, VARCHAR, VARCHAR, VARCHAR, VARCHAR, VARCHAR,
                            NUMERIC, NUMERIC, VARCHAR, VARCHAR,
                            NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC,
                            JSON, VARCHAR, VARCHAR, VARCHAR, DATE, VARCHAR,
                            JSON, JSON, JSON, JSON, JSONB, VARCHAR, TEXT, TEXT, TEXT
                        ) OWNER TO "revy_migration_owner";
                        ALTER FUNCTION {q_schema}.fn_deactivate_quotation(VARCHAR, VARCHAR, VARCHAR, VARCHAR, VARCHAR, TEXT, VARCHAR, VARCHAR)
                            OWNER TO "revy_migration_owner";
                        ALTER FUNCTION {q_schema}.fn_reconcile_deactivate_pi(VARCHAR, VARCHAR, VARCHAR, VARCHAR, VARCHAR, TEXT, VARCHAR)
                            OWNER TO "revy_migration_owner";
                    END IF;

                    IF EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'revy_app_user') THEN
                        EXECUTE 'REVOKE CREATE ON SCHEMA ' || {repr(q_schema)} || ' FROM "revy_app_user", PUBLIC';
                        EXECUTE 'GRANT USAGE ON SCHEMA ' || {repr(q_schema)} || ' TO "revy_app_user"';

                        FOR v_tbl IN SELECT unnest(ARRAY[{select_only_sql}]) LOOP
                            IF EXISTS (SELECT 1 FROM pg_catalog.pg_tables WHERE schemaname = pg_catalog.current_schema() AND tablename = v_tbl) THEN
                                EXECUTE format('REVOKE ALL ON {q_schema}.%I FROM "revy_app_user"', v_tbl);
                                EXECUTE format('GRANT SELECT ON {q_schema}.%I TO "revy_app_user"', v_tbl);
                            END IF;
                        END LOOP;

                        FOR v_tbl IN SELECT unnest(ARRAY[{sel_ins_sql}]) LOOP
                            IF EXISTS (SELECT 1 FROM pg_catalog.pg_tables WHERE schemaname = pg_catalog.current_schema() AND tablename = v_tbl) THEN
                                EXECUTE format('REVOKE ALL ON {q_schema}.%I FROM "revy_app_user"', v_tbl);
                                EXECUTE format('GRANT SELECT, INSERT ON {q_schema}.%I TO "revy_app_user"', v_tbl);
                            END IF;
                        END LOOP;

                        FOR v_tbl IN SELECT unnest(ARRAY[{sel_ins_upd_sql}]) LOOP
                            IF EXISTS (SELECT 1 FROM pg_catalog.pg_tables WHERE schemaname = pg_catalog.current_schema() AND tablename = v_tbl) THEN
                                EXECUTE format('REVOKE ALL ON {q_schema}.%I FROM "revy_app_user"', v_tbl);
                                EXECUTE format('GRANT SELECT, INSERT, UPDATE ON {q_schema}.%I TO "revy_app_user"', v_tbl);
                            END IF;
                        END LOOP;

                        FOR v_tbl IN SELECT unnest(ARRAY[{sel_ins_del_sql}]) LOOP
                            IF EXISTS (SELECT 1 FROM pg_catalog.pg_tables WHERE schemaname = pg_catalog.current_schema() AND tablename = v_tbl) THEN
                                EXECUTE format('REVOKE ALL ON {q_schema}.%I FROM "revy_app_user"', v_tbl);
                                EXECUTE format('GRANT SELECT, INSERT, DELETE ON {q_schema}.%I TO "revy_app_user"', v_tbl);
                            END IF;
                        END LOOP;

                        FOR v_tbl IN SELECT unnest(ARRAY[{full_dml_sql}]) LOOP
                            IF EXISTS (SELECT 1 FROM pg_catalog.pg_tables WHERE schemaname = pg_catalog.current_schema() AND tablename = v_tbl) THEN
                                EXECUTE format('REVOKE ALL ON {q_schema}.%I FROM "revy_app_user"', v_tbl);
                                EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON {q_schema}.%I TO "revy_app_user"', v_tbl);
                            END IF;
                        END LOOP;

                        IF EXISTS (SELECT 1 FROM pg_catalog.pg_tables WHERE schemaname = pg_catalog.current_schema() AND tablename = 'crm_opportunity_quotations') THEN
                            REVOKE ALL ON {q_schema}."crm_opportunity_quotations" FROM "revy_app_user";
                            GRANT SELECT, INSERT ON {q_schema}."crm_opportunity_quotations" TO "revy_app_user";
                            GRANT UPDATE (
                                reference_name, title, selected_address_type,
                                kind_attention_title, kind_attention_name,
                                amount, subtotal, currency, quotation_date, valid_until_date,
                                terms_and_conditions, notes, tax_type, tax_configuration_id,
                                updated_by_id, updated_at
                            ) ON {q_schema}."crm_opportunity_quotations" TO "revy_app_user";
                        END IF;

                        GRANT EXECUTE ON FUNCTION {q_schema}.fn_activate_quotation(
                            VARCHAR, VARCHAR, VARCHAR, VARCHAR, VARCHAR, VARCHAR,
                            NUMERIC, NUMERIC, VARCHAR, VARCHAR,
                            NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC,
                            JSON, VARCHAR, VARCHAR, VARCHAR, DATE, VARCHAR,
                            JSON, JSON, JSON, JSON, JSONB, VARCHAR, TEXT, TEXT, TEXT
                        ) TO "revy_app_user";
                        GRANT EXECUTE ON FUNCTION {q_schema}.fn_deactivate_quotation(VARCHAR, VARCHAR, VARCHAR, VARCHAR, VARCHAR, TEXT, VARCHAR, VARCHAR)
                            TO "revy_app_user";
                        GRANT EXECUTE ON FUNCTION {q_schema}.fn_reconcile_deactivate_pi(VARCHAR, VARCHAR, VARCHAR, VARCHAR, VARCHAR, TEXT, VARCHAR)
                            TO "revy_app_user";
                    END IF;
                END
                $$;
                """
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    is_sqlite = bind.dialect.name == "sqlite"
    is_pg = bind.dialect.name == "postgresql"
    tables = inspector.get_table_names()

    if is_pg:
        q_schema = _validated_quoted_schema(bind)
        bind.execute(
            sa.text(
                f"""
                DROP TRIGGER IF EXISTS trg_quotation_transition_integrity ON {q_schema}."crm_opportunity_quotations";
                DROP TRIGGER IF EXISTS trg_audit_logs_provenance ON {q_schema}."audit_logs";
                DROP TRIGGER IF EXISTS trg_pi_item_immutable ON {q_schema}."crm_proforma_invoice_items";
                DROP TRIGGER IF EXISTS trg_pi_revision_immutable ON {q_schema}."crm_proforma_invoice_revisions";
                DROP TRIGGER IF EXISTS trg_pi_master_immutable ON {q_schema}."crm_proforma_invoices";
                DROP TRIGGER IF EXISTS trg_quotation_item_immutable ON {q_schema}."crm_opportunity_quotation_items";
                DROP TRIGGER IF EXISTS trg_quotation_immutable ON {q_schema}."crm_opportunity_quotations";
                DROP TRIGGER IF EXISTS trg_quotation_insert_guard ON {q_schema}."crm_opportunity_quotations";

                DROP FUNCTION IF EXISTS {q_schema}.fn_reconcile_deactivate_pi(VARCHAR, VARCHAR, VARCHAR, VARCHAR, VARCHAR, TEXT, VARCHAR);
                DROP FUNCTION IF EXISTS {q_schema}.fn_deactivate_quotation(VARCHAR, VARCHAR, VARCHAR, VARCHAR, VARCHAR, TEXT, VARCHAR, VARCHAR);
                DROP FUNCTION IF EXISTS {q_schema}.fn_activate_quotation(
                    VARCHAR, VARCHAR, VARCHAR, VARCHAR, VARCHAR, VARCHAR,
                    NUMERIC, NUMERIC, VARCHAR, VARCHAR,
                    NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC, NUMERIC,
                    JSON, VARCHAR, VARCHAR, VARCHAR, DATE, VARCHAR,
                    JSON, JSON, JSON, JSON, JSONB, VARCHAR, TEXT, TEXT, TEXT
                );
                DROP FUNCTION IF EXISTS {q_schema}.fn_trg_quotation_transition_integrity();
                DROP FUNCTION IF EXISTS {q_schema}.fn_trg_audit_logs_provenance();
                DROP FUNCTION IF EXISTS {q_schema}.fn_trg_pi_item_immutable();
                DROP FUNCTION IF EXISTS {q_schema}.fn_trg_pi_revision_immutable();
                DROP FUNCTION IF EXISTS {q_schema}.fn_trg_pi_master_immutable();
                DROP FUNCTION IF EXISTS {q_schema}.fn_trg_quotation_item_immutable();
                DROP FUNCTION IF EXISTS {q_schema}.fn_trg_quotation_immutable();
                DROP FUNCTION IF EXISTS {q_schema}.fn_trg_quotation_insert_guard();
                """
            )
        )

    if 'crm_proforma_invoice_revisions' in tables:
        rev_cols = [c['name'] for c in inspector.get_columns('crm_proforma_invoice_revisions')]
        for col_name in (
            'financial_snapshot',
            'discount_amount',
            'address_snapshot',
            'kind_attention_name',
            'kind_attention_title',
            'reference_name',
        ):
            if col_name in rev_cols:
                op.drop_column('crm_proforma_invoice_revisions', col_name)

    if 'crm_proforma_invoices' in tables:
        pi_cols = [c['name'] for c in inspector.get_columns('crm_proforma_invoices')]
        pi_indexes = [ix['name'] for ix in inspector.get_indexes('crm_proforma_invoices')]
        pi_checks = [ck['name'] for ck in inspector.get_check_constraints('crm_proforma_invoices')] if hasattr(inspector, 'get_check_constraints') else []
        pi_fks = [fk['name'] for fk in inspector.get_foreign_keys('crm_proforma_invoices')]

        for ix_name in (
            'uq_crm_pi_one_active_per_opp',
            'uq_crm_pi_quotation_id_activation',
            'ix_crm_pi_issued_at',
            'ix_crm_pi_origin',
            'ix_crm_pi_is_active',
        ):
            if ix_name in pi_indexes:
                op.drop_index(ix_name, table_name='crm_proforma_invoices')

        if is_sqlite:
            with op.batch_alter_table('crm_proforma_invoices') as batch_op:
                for ck_name in ('ck_crm_pi_activation_has_quote', 'ck_crm_pi_lifecycle_origin'):
                    if ck_name in pi_checks:
                        batch_op.drop_constraint(ck_name, type_='check')
        else:
            for ck_name in ('ck_crm_pi_activation_has_quote', 'ck_crm_pi_lifecycle_origin'):
                if ck_name in pi_checks:
                    op.drop_constraint(ck_name, 'crm_proforma_invoices', type_='check')
            for fk_name in ('fk_crm_pi_deactivated_by', 'fk_crm_pi_quotation_restrict', 'fk_crm_pi_opportunity_restrict', 'fk_crm_pi_account_restrict'):
                if fk_name in pi_fks:
                    op.drop_constraint(fk_name, 'crm_proforma_invoices', type_='foreignkey')
            op.create_foreign_key('crm_proforma_invoices_quotation_id_fkey', 'crm_proforma_invoices', 'crm_opportunity_quotations', ['quotation_id'], ['id'], ondelete='CASCADE')
            op.create_foreign_key('crm_proforma_invoices_opportunity_id_fkey', 'crm_proforma_invoices', 'crm_opportunities', ['opportunity_id'], ['id'], ondelete='CASCADE')
            op.create_foreign_key('crm_proforma_invoices_account_id_fkey', 'crm_proforma_invoices', 'accounts', ['account_id'], ['id'], ondelete='CASCADE')

        for col_name in ('deactivated_by_id', 'deactivated_at', 'issued_at', 'lifecycle_origin', 'is_active'):
            if col_name in pi_cols:
                op.drop_column('crm_proforma_invoices', col_name)
