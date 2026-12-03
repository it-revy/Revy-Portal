-- =============================================================================
-- REVY Portal Phase 3: Least-Privilege PostgreSQL Role Provisioning Template
-- =============================================================================
-- DO NOT execute automatically against shared Neon or production without explicit
-- authorization and Neon owner verification (Workstream C).
--
-- Roles:
--   1. revy_migration_owner : Owns schema objects, tables, triggers, and functions.
--   2. revy_app_user        : Runtime application role used by FastAPI DATABASE_URL.
--                             Must NOT have SUPERUSER, CREATEDB, CREATEROLE,
--                             BYPASSRLS, or membership in neon_superuser.
-- =============================================================================

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'revy_migration_owner') THEN
        CREATE ROLE revy_migration_owner
            WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOREPLICATION
            PASSWORD 'CHANGE_ME_MIGRATION_OWNER_PASSWORD';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'revy_app_user') THEN
        CREATE ROLE revy_app_user
            WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS NOREPLICATION INHERIT
            PASSWORD 'CHANGE_ME_APP_USER_PASSWORD';
    END IF;
END
$$;

-- Transfer schema and table ownership to revy_migration_owner before running e4f5a6b7c8d9
ALTER SCHEMA public OWNER TO revy_migration_owner;
REVOKE CREATE ON SCHEMA public FROM revy_app_user, PUBLIC;
GRANT USAGE ON SCHEMA public TO revy_app_user;

DO $$
DECLARE
    v_tbl TEXT;
BEGIN
    FOR v_tbl IN
        SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname = 'public'
    LOOP
        EXECUTE format('ALTER TABLE public.%I OWNER TO revy_migration_owner', v_tbl);
    END LOOP;
END
$$;
