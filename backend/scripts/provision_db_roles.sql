-- =============================================================================
-- REVY Portal Phase 3: Least-Privilege PostgreSQL Role Provisioning & Hardening
-- =============================================================================
-- Provisioning template compatible with managed Neon PostgreSQL (non-superuser
-- neondb_owner with CREATEROLE) and isolated local PostgreSQL verification.
--
-- IMPORTANT: Replace or rotate placeholder passwords via parameterized SQL
-- (ALTER ROLE ... WITH PASSWORD ...) immediately inside the provisioning
-- transaction when deploying to shared/non-prod/production databases. Never
-- commit or log real credentials.
--
-- Roles:
--   1. revy_migration_owner : Owns schema public, tables, sequences, triggers,
--                             and functions; executes Alembic migrations.
--   2. revy_app_user        : Runtime application role used by FastAPI DATABASE_URL.
--                             Must NOT have SUPERUSER, CREATEDB, CREATEROLE,
--                             BYPASSRLS, schema CREATE, or object ownership.
-- =============================================================================

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'revy_migration_owner') THEN
        CREATE ROLE revy_migration_owner
            WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOREPLICATION INHERIT
            PASSWORD 'CHANGE_ME_MIGRATION_OWNER_PASSWORD';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'revy_app_user') THEN
        CREATE ROLE revy_app_user
            WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOREPLICATION INHERIT
            PASSWORD 'CHANGE_ME_APP_USER_PASSWORD';
    END IF;

    -- PostgreSQL 16+ / Neon compatibility: ensure invoking DB owner can SET ROLE
    -- when transferring existing objects to revy_migration_owner.
    IF NOT pg_catalog.pg_has_role(current_user, 'revy_migration_owner', 'SET') THEN
        EXECUTE format('GRANT revy_migration_owner TO %I', current_user);
    END IF;
END
$$;

-- Restrict public schema & establish revy_migration_owner ownership
ALTER SCHEMA public OWNER TO revy_migration_owner;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM revy_app_user;
GRANT ALL ON SCHEMA public TO revy_migration_owner;
GRANT USAGE ON SCHEMA public TO revy_app_user;

-- Ensure future objects created by revy_migration_owner fail closed (no implicit PUBLIC ACLs)
ALTER DEFAULT PRIVILEGES FOR ROLE revy_migration_owner IN SCHEMA public REVOKE ALL ON TABLES FROM PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE revy_migration_owner IN SCHEMA public REVOKE ALL ON SEQUENCES FROM PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE revy_migration_owner IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM PUBLIC;

-- Transfer all existing tables, sequences, and functions in public to revy_migration_owner
-- and synchronize least-privilege revy_app_user grants across migrated tables.
DO $$
DECLARE
    v_tbl TEXT;
    v_seq TEXT;
    v_fn  RECORD;
    c_select_only TEXT[] := ARRAY[
        'alembic_version',
        'departments',
        'files',
        'crm_proforma_invoices',
        'crm_proforma_invoice_revisions',
        'crm_proforma_invoice_items'
    ];
    c_select_insert TEXT[] := ARRAY[
        'audit_logs',
        'crm_opportunity_stage_history',
        'crm_service_price_history',
        'crm_package_components',
        'crm_package_addon_configurations'
    ];
    c_select_insert_update TEXT[] := ARRAY[
        'users',
        'roles',
        'permissions',
        'modules',
        'module_roles',
        'employees',
        'notifications',
        'breakfast_settings',
        'breakfast_reasons',
        'breakfast_non_participation_periods',
        'breakfast_daily_entries',
        'breakfast_temporary_requests',
        'breakfast_fund_requests',
        'breakfast_money_transactions',
        'bms_beverages',
        'bms_beverage_entries',
        'accounts',
        'contacts',
        'leads',
        'lead_communications',
        'crm_lead_nurturing',
        'crm_nurturing_activities',
        'crm_opportunities',
        'crm_consulting_engagements',
        'crm_sample_submissions',
        'crm_sample_tests',
        'crm_testing_charges',
        'crm_product_transactions',
        'crm_idempotency_records',
        'crm_sequences',
        'crm_service_categories',
        'crm_billing_units',
        'crm_reporting_units',
        'crm_sample_types',
        'crm_testing_methods',
        'crm_currencies',
        'crm_tax_configurations',
        'crm_services',
        'crm_packages',
        'crm_package_versions',
        'crm_company_settings'
    ];
    c_select_insert_delete TEXT[] := ARRAY[
        'role_permissions',
        'user_roles',
        'module_role_permissions'
    ];
    c_full_dml TEXT[] := ARRAY[
        'user_module_memberships',
        'breakfast_records',
        'breakfast_additional_orders',
        'breakfast_orders',
        'breakfast_order_items',
        'public_holidays',
        'lead_requirement_types',
        'lead_contact_methods',
        'lead_additional_contacts',
        'crm_milestones',
        'crm_tax_rates',
        'crm_service_sample_types',
        'crm_service_testing_methods',
        'crm_service_reporting_parameters',
        'crm_opportunity_quotation_items'
    ];
BEGIN
    -- 1. Ownership transfer: all tables
    FOR v_tbl IN
        SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = 'public'
    LOOP
        EXECUTE format('ALTER TABLE public.%I OWNER TO revy_migration_owner', v_tbl);
    END LOOP;

    -- 2. Ownership transfer & runtime grant: all sequences (if any)
    FOR v_seq IN
        SELECT c.relname
        FROM pg_catalog.pg_class c
        JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'public' AND c.relkind = 'S'
    LOOP
        EXECUTE format('ALTER SEQUENCE public.%I OWNER TO revy_migration_owner', v_seq);
        EXECUTE format('REVOKE ALL ON SEQUENCE public.%I FROM PUBLIC', v_seq);
        EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE public.%I TO revy_app_user', v_seq);
    END LOOP;

    -- 3. Ownership transfer & PUBLIC EXECUTE revoke: all functions/procedures
    FOR v_fn IN
        SELECT p.proname, pg_catalog.pg_get_function_identity_arguments(p.oid) AS args, p.prokind
        FROM pg_catalog.pg_proc p
        JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = 'public' AND p.prokind IN ('f', 'p')
    LOOP
        IF v_fn.prokind = 'p' THEN
            EXECUTE format('ALTER PROCEDURE public.%I(%s) OWNER TO revy_migration_owner', v_fn.proname, v_fn.args);
            EXECUTE format('REVOKE ALL ON PROCEDURE public.%I(%s) FROM PUBLIC', v_fn.proname, v_fn.args);
        ELSE
            EXECUTE format('ALTER FUNCTION public.%I(%s) OWNER TO revy_migration_owner', v_fn.proname, v_fn.args);
            EXECUTE format('REVOKE ALL ON FUNCTION public.%I(%s) FROM PUBLIC', v_fn.proname, v_fn.args);
        END IF;
    END LOOP;

    -- 4. Least-privilege table grants on existing public tables
    FOREACH v_tbl IN ARRAY c_select_only LOOP
        IF EXISTS (SELECT 1 FROM pg_catalog.pg_tables WHERE schemaname = 'public' AND tablename = v_tbl) THEN
            EXECUTE format('REVOKE ALL ON public.%I FROM revy_app_user, PUBLIC', v_tbl);
            EXECUTE format('GRANT SELECT ON public.%I TO revy_app_user', v_tbl);
        END IF;
    END LOOP;

    FOREACH v_tbl IN ARRAY c_select_insert LOOP
        IF EXISTS (SELECT 1 FROM pg_catalog.pg_tables WHERE schemaname = 'public' AND tablename = v_tbl) THEN
            EXECUTE format('REVOKE ALL ON public.%I FROM revy_app_user, PUBLIC', v_tbl);
            EXECUTE format('GRANT SELECT, INSERT ON public.%I TO revy_app_user', v_tbl);
        END IF;
    END LOOP;

    FOREACH v_tbl IN ARRAY c_select_insert_update LOOP
        IF EXISTS (SELECT 1 FROM pg_catalog.pg_tables WHERE schemaname = 'public' AND tablename = v_tbl) THEN
            EXECUTE format('REVOKE ALL ON public.%I FROM revy_app_user, PUBLIC', v_tbl);
            EXECUTE format('GRANT SELECT, INSERT, UPDATE ON public.%I TO revy_app_user', v_tbl);
        END IF;
    END LOOP;

    FOREACH v_tbl IN ARRAY c_select_insert_delete LOOP
        IF EXISTS (SELECT 1 FROM pg_catalog.pg_tables WHERE schemaname = 'public' AND tablename = v_tbl) THEN
            EXECUTE format('REVOKE ALL ON public.%I FROM revy_app_user, PUBLIC', v_tbl);
            EXECUTE format('GRANT SELECT, INSERT, DELETE ON public.%I TO revy_app_user', v_tbl);
        END IF;
    END LOOP;

    FOREACH v_tbl IN ARRAY c_full_dml LOOP
        IF EXISTS (SELECT 1 FROM pg_catalog.pg_tables WHERE schemaname = 'public' AND tablename = v_tbl) THEN
            EXECUTE format('REVOKE ALL ON public.%I FROM revy_app_user, PUBLIC', v_tbl);
            EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON public.%I TO revy_app_user', v_tbl);
        END IF;
    END LOOP;

    -- 5. Column-restricted UPDATE on crm_opportunity_quotations
    IF EXISTS (SELECT 1 FROM pg_catalog.pg_tables WHERE schemaname = 'public' AND tablename = 'crm_opportunity_quotations') THEN
        REVOKE ALL ON public."crm_opportunity_quotations" FROM revy_app_user, PUBLIC;
        GRANT SELECT, INSERT ON public."crm_opportunity_quotations" TO revy_app_user;
        GRANT UPDATE (
            reference_name, title, selected_address_type,
            kind_attention_title, kind_attention_name,
            amount, subtotal, currency, quotation_date, valid_until_date,
            terms_and_conditions, notes, tax_type, tax_configuration_id,
            updated_by_id, updated_at
        ) ON public."crm_opportunity_quotations" TO revy_app_user;
    END IF;

    -- 6. Execute permissions strictly on controlled commercial lifecycle functions
    FOR v_fn IN
        SELECT p.proname, pg_catalog.pg_get_function_identity_arguments(p.oid) AS args
        FROM pg_catalog.pg_proc p
        JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = 'public'
          AND p.proname IN ('fn_activate_quotation', 'fn_deactivate_quotation', 'fn_reconcile_deactivate_pi')
    LOOP
        EXECUTE format('GRANT EXECUTE ON FUNCTION public.%I(%s) TO revy_app_user', v_fn.proname, v_fn.args);
    END LOOP;
END
$$;
