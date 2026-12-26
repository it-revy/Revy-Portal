"""CRM audit classification and append-only trigger

Revision ID: c2d3e4f5a6b7
Revises: b1c2d3e4f5a6
Create Date: 2026-12-01 10:15:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.engine.reflection import Inspector


# revision identifiers, used by Alembic.
revision: str = 'c2d3e4f5a6b7'
down_revision: Union[str, None] = 'b1c2d3e4f5a6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


VERIFIED_CRM_AUDIT_PAIRS = (
    ('CRM_ACCOUNT_CREATED', 'ACCOUNT'),
    ('CRM_ACCOUNT_UPDATED', 'ACCOUNT'),
    ('CRM_CONTACT_CREATED', 'CONTACT'),
    ('CRM_CONTACT_UPDATED', 'CONTACT'),
    ('CRM_LEAD_CREATED', 'LEAD'),
    ('CRM_LEAD_REASSIGNED', 'LEAD'),
    ('CRM_LEAD_STATUS_CHANGED', 'LEAD'),
    ('CRM_LEAD_QUALIFIED', 'LEAD'),
    ('CRM_LEAD_DISQUALIFIED', 'LEAD'),
    ('CRM_CUSTOMER_RESPONSE_RECORDED', 'LEAD'),
    ('CRM_NURTURING_ACTIVITY_COMPLETED', 'LEAD'),
    ('CRM_NURTURING_ACTIVITY_RESCHEDULED', 'LEAD'),
    ('CRM_NURTURING_ACTIVITY_SKIPPED', 'LEAD'),
    ('CRM_NURTURING_PAUSED', 'LEAD'),
    ('CRM_NURTURING_RESUMED', 'LEAD'),
    ('CRM_NURTURING_CANCELLED', 'LEAD'),
    ('CRM_COMMUNICATION_LOGGED', 'COMMUNICATION'),
    ('CRM_OPPORTUNITY_CREATED', 'OPPORTUNITY'),
    ('CRM_OPPORTUNITY_STAGE_CHANGED', 'OPPORTUNITY'),
    ('CRM_OPPORTUNITY_UPDATED', 'OPPORTUNITY'),
    ('CRM_OPPORTUNITY_ORDER_CONFIRMED', 'OPPORTUNITY'),
    ('CRM_OPPORTUNITY_PAYMENT_TRACKING_STARTED', 'OPPORTUNITY'),
    ('CRM_OPPORTUNITY_MARKED_DORMANT', 'OPPORTUNITY'),
    ('CRM_OPPORTUNITY_REACTIVATED', 'OPPORTUNITY'),
    ('CRM_OPPORTUNITY_REQUIREMENTS_ROUTED', 'OPPORTUNITY'),
    ('CRM_OPPORTUNITY_REOPENED', 'OPPORTUNITY'),
    ('CRM_MILESTONE_CREATED', 'MILESTONE'),
    ('CRM_MILESTONE_STATUS_CHANGED', 'MILESTONE'),
    ('CRM_MILESTONE_DELETED', 'MILESTONE'),
    ('CRM_QUOTATION_CREATED', 'QUOTATION'),
    ('CRM_QUOTATION_UPDATED', 'QUOTATION'),
    ('CRM_QUOTATION_SUBMITTED', 'QUOTATION'),
    ('CRM_QUOTATION_APPROVED', 'QUOTATION'),
    ('CRM_QUOTATION_REJECTED', 'QUOTATION'),
    ('CRM_QUOTATION_SHARED', 'QUOTATION'),
    ('CRM_QUOTATION_REVISED', 'QUOTATION'),
    ('CRM_QUOTATION_SAVED', 'QUOTATION'),
    ('CRM_QUOTATION_ITEM_ADDED', 'QUOTATION_ITEM'),
    ('CRM_QUOTATION_PACKAGE_ADDED', 'QUOTATION_ITEM'),
    ('CRM_QUOTATION_ADDON_ADDED', 'QUOTATION_ITEM'),
    ('CRM_QUOTATION_CUSTOM_ITEM_ADDED', 'QUOTATION_ITEM'),
    ('CRM_QUOTATION_ITEM_REMOVED', 'QUOTATION_ITEM'),
    ('CRM_PROFORMA_INVOICE_CREATED', 'PROFORMA_INVOICE'),
    ('CRM_PROFORMA_INVOICE_EDITED', 'PROFORMA_INVOICE'),
    ('CRM_PROFORMA_INVOICE_REVISED', 'PROFORMA_INVOICE'),
    ('CRM_COMPANY_SETTINGS_UPDATED', 'COMPANY_SETTINGS'),
    ('CRM_COMPANY_SIGNATURE_UPLOADED', 'COMPANY_SETTINGS'),
    ('CRM_COMPANY_SIGNATURE_REMOVED', 'COMPANY_SETTINGS'),
    ('CRM_USER_ASSIGNED_TO_MODULE', 'CRM_USER'),
    ('CRM_USER_MEMBERSHIP_REMOVED', 'CRM_USER'),
    ('CRM_USER_ACCESS_GRANTED', 'CRM_USER'),
    ('CRM_USER_ACCESS_REVOKED', 'CRM_USER'),
    ('CRM_USER_ROLE_CHANGED', 'CRM_USER'),
    ('CRM_CATALOGUE_CATEGORY_CREATED', 'SERVICE_CATEGORY'),
    ('CRM_CATALOGUE_CATEGORY_UPDATED', 'SERVICE_CATEGORY'),
    ('CRM_CATALOGUE_CATEGORY_DELETED', 'SERVICE_CATEGORY'),
    ('CRM_CATALOGUE_CATEGORY_RESTORED', 'SERVICE_CATEGORY'),
    ('CRM_CATALOGUE_BILLING_UNIT_CREATED', 'BILLING_UNIT'),
    ('CRM_CATALOGUE_BILLING_UNIT_UPDATED', 'BILLING_UNIT'),
    ('CRM_CATALOGUE_REPORTING_UNIT_CREATED', 'REPORTING_UNIT'),
    ('CRM_CATALOGUE_REPORTING_UNIT_UPDATED', 'REPORTING_UNIT'),
    ('CRM_CATALOGUE_SAMPLE_TYPE_CREATED', 'SAMPLE_TYPE'),
    ('CRM_CATALOGUE_SAMPLE_TYPE_UPDATED', 'SAMPLE_TYPE'),
    ('CRM_CATALOGUE_TESTING_METHOD_CREATED', 'TESTING_METHOD'),
    ('CRM_CATALOGUE_TESTING_METHOD_UPDATED', 'TESTING_METHOD'),
    ('CRM_CATALOGUE_CURRENCY_CREATED', 'CURRENCY'),
    ('CRM_CATALOGUE_CURRENCY_UPDATED', 'CURRENCY'),
    ('CRM_CATALOGUE_TAX_CONFIG_CREATED', 'TAX_CONFIGURATION'),
    ('CRM_CATALOGUE_TAX_CONFIG_UPDATED', 'TAX_CONFIGURATION'),
    ('CRM_CATALOGUE_SERVICE_CREATED', 'SERVICE'),
    ('CRM_CATALOGUE_SERVICE_UPDATED', 'SERVICE'),
    ('CRM_CATALOGUE_SERVICE_DELETED', 'SERVICE'),
    ('CRM_CATALOGUE_PACKAGE_CREATED', 'PACKAGE'),
    ('CRM_CATALOGUE_PACKAGE_UPDATED', 'PACKAGE'),
    ('CRM_CATALOGUE_PACKAGE_VERSION_CREATED', 'PACKAGE_VERSION'),
)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    is_pg = bind.dialect.name == "postgresql"
    tables = inspector.get_table_names()

    if 'audit_logs' not in tables:
        return

    # Step 2A: Add columns & indexes
    cols = [c['name'] for c in inspector.get_columns('audit_logs')]
    indexes = [ix['name'] for ix in inspector.get_indexes('audit_logs')]

    for col_name, col_type in [
        ('actor_user_id', sa.String(length=36)),
        ('entity_type', sa.String(length=60)),
        ('version_reference', sa.String(length=100)),
        ('reason', sa.Text()),
    ]:
        if col_name not in cols:
            op.add_column('audit_logs', sa.Column(col_name, col_type, nullable=True))

    if 'ix_audit_logs_application_ts' not in indexes:
        op.create_index('ix_audit_logs_application_ts', 'audit_logs', ['application', 'timestamp'], unique=False)
    if 'ix_audit_logs_actor_user_id' not in indexes:
        op.create_index('ix_audit_logs_actor_user_id', 'audit_logs', ['actor_user_id'], unique=False)
    if 'ix_audit_logs_entity_type' not in indexes:
        op.create_index('ix_audit_logs_entity_type', 'audit_logs', ['entity_type'], unique=False)
    if 'ix_audit_logs_version_ref' not in indexes:
        op.create_index('ix_audit_logs_version_ref', 'audit_logs', ['version_reference'], unique=False)

    # Step 2B-1: Conservative NULL-entity_type Evidence Resolver (executed before append-only trigger)
    # Strictly eligible only for (application IS NULL OR TRIM(application) = '' OR UPPER(application) = 'BREAKFAST')
    resolver_rules = [
        ('ACCOUNT', ('CRM_ACCOUNT_CREATED', 'CRM_ACCOUNT_UPDATED'), 'accounts'),
        ('CONTACT', ('CRM_CONTACT_CREATED', 'CRM_CONTACT_UPDATED'), 'contacts'),
        ('LEAD', ('CRM_LEAD_CREATED', 'CRM_LEAD_REASSIGNED', 'CRM_LEAD_STATUS_CHANGED', 'CRM_LEAD_QUALIFIED', 'CRM_LEAD_DISQUALIFIED'), 'leads'),
        ('COMMUNICATION', ('CRM_COMMUNICATION_LOGGED',), 'lead_communications'),
        ('OPPORTUNITY', ('CRM_OPPORTUNITY_CREATED',), 'crm_opportunities'),
        ('PROFORMA_INVOICE', ('CRM_PROFORMA_INVOICE_EDITED',), 'crm_proforma_invoices'),
        ('CRM_USER', ('CRM_USER_ACCESS_GRANTED', 'CRM_USER_ACCESS_REVOKED', 'CRM_USER_ROLE_CHANGED'), 'users'),
    ]
    for entity_type_val, actions, target_table in resolver_rules:
        if target_table not in tables:
            continue
        action_list = ", ".join(f"'{a}'" for a in actions)
        bind.execute(
            sa.text(
                f"""
                UPDATE audit_logs
                SET entity_type = :etype
                WHERE entity_type IS NULL
                  AND target_record_id IS NOT NULL
                  AND (application IS NULL OR TRIM(application) = '' OR UPPER(application) = 'BREAKFAST')
                  AND action IN ({action_list})
                  AND EXISTS (SELECT 1 FROM {target_table} t WHERE t.id = audit_logs.target_record_id)
                """
            ),
            {"etype": entity_type_val},
        )

    # Step 2B-2: Strict paired (action, entity_type) backfill across all 75 verified pairs
    if is_pg:
        values_sql = ",\n            ".join(f"('{act}', '{et}')" for act, et in VERIFIED_CRM_AUDIT_PAIRS)
        bind.execute(
            sa.text(
                f"""
                WITH verified_crm_audit_map(action, entity_type) AS (
                    VALUES
                        {values_sql}
                )
                UPDATE audit_logs AS a
                SET application = 'CRM'
                FROM verified_crm_audit_map AS m
                WHERE (a.application IS NULL OR TRIM(a.application) = '' OR UPPER(a.application) = 'BREAKFAST')
                  AND a.action = m.action
                  AND a.entity_type = m.entity_type
                """
            )
        )
    else:
        for act, et in VERIFIED_CRM_AUDIT_PAIRS:
            bind.execute(
                sa.text(
                    """
                    UPDATE audit_logs
                    SET application = 'CRM'
                    WHERE (application IS NULL OR TRIM(application) = '' OR UPPER(application) = 'BREAKFAST')
                      AND action = :act
                      AND entity_type = :et
                    """
                ),
                {"act": act, "et": et},
            )

    # Step 2C: Install PostgreSQL append-only trigger (after historical backfill completes)
    if is_pg:
        bind.execute(
            sa.text(
                """
                CREATE OR REPLACE FUNCTION prevent_audit_log_mutation()
                RETURNS TRIGGER AS $$
                BEGIN
                    RAISE EXCEPTION 'audit_logs is append-only; % prohibited on id=%', TG_OP, OLD.id
                        USING ERRCODE = '42501';
                END;
                $$ LANGUAGE plpgsql;

                REVOKE ALL ON FUNCTION prevent_audit_log_mutation() FROM PUBLIC;

                DROP TRIGGER IF EXISTS trg_audit_logs_append_only ON audit_logs;
                CREATE TRIGGER trg_audit_logs_append_only
                BEFORE UPDATE OR DELETE ON audit_logs
                FOR EACH ROW EXECUTE FUNCTION prevent_audit_log_mutation();
                """
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    is_pg = bind.dialect.name == "postgresql"
    tables = inspector.get_table_names()

    if 'audit_logs' not in tables:
        return

    if is_pg:
        bind.execute(sa.text("DROP TRIGGER IF EXISTS trg_audit_logs_append_only ON audit_logs"))
        bind.execute(sa.text("DROP FUNCTION IF EXISTS prevent_audit_log_mutation()"))

    indexes = [ix['name'] for ix in inspector.get_indexes('audit_logs')]
    cols = [c['name'] for c in inspector.get_columns('audit_logs')]

    for ix_name in (
        'ix_audit_logs_version_ref',
        'ix_audit_logs_entity_type',
        'ix_audit_logs_actor_user_id',
        'ix_audit_logs_application_ts',
    ):
        if ix_name in indexes:
            op.drop_index(ix_name, table_name='audit_logs')

    for col_name in ('reason', 'version_reference', 'entity_type', 'actor_user_id'):
        if col_name in cols:
            op.drop_column('audit_logs', col_name)
