-- Synthetic fixture ONLY. Executed by run_lab.sh on a fresh private cluster.
-- Bootstrap creates distinct role identities. Runtime never inherits owner.
CREATE ROLE hd_owner NOLOGIN NOSUPERUSER NOBYPASSRLS;
CREATE ROLE hd_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
    NOINHERIT NOBYPASSRLS;
CREATE ROLE hd_writer LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
    NOINHERIT NOBYPASSRLS;
CREATE ROLE hd_north LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
    NOINHERIT NOBYPASSRLS;
CREATE ROLE hd_south LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
    NOINHERIT NOBYPASSRLS;
CREATE SCHEMA hd AUTHORIZATION hd_owner;
REVOKE ALL ON SCHEMA hd FROM PUBLIC;
SET ROLE hd_owner;
CREATE TABLE hd.ticket (
    tenant_id text NOT NULL CHECK (tenant_id IN ('north','south')),
    ticket_id text NOT NULL,
    body text NOT NULL,
    PRIMARY KEY (tenant_id, ticket_id)
);
INSERT INTO hd.ticket VALUES
    ('north', 'shared-1', 'North synthetic ticket'),
    ('south', 'shared-1', 'South synthetic ticket');

ALTER TABLE hd.ticket ENABLE ROW LEVEL SECURITY;
ALTER TABLE hd.ticket FORCE ROW LEVEL SECURITY;
REVOKE ALL ON hd.ticket FROM PUBLIC;
GRANT USAGE ON SCHEMA hd TO hd_reader, hd_writer, hd_north, hd_south;
GRANT SELECT ON hd.ticket TO hd_reader;
GRANT SELECT, INSERT, UPDATE, DELETE ON hd.ticket TO hd_writer;
GRANT SELECT, INSERT, UPDATE, DELETE ON hd.ticket TO hd_north, hd_south;

-- Pattern A: defense against accidentally omitted query predicates.
-- The application must supply independently validated tenant context.
-- This context is NOT proof of tenant identity.
CREATE POLICY shared_read ON hd.ticket FOR SELECT
    TO hd_reader, hd_writer
    USING (
        tenant_id = NULLIF(
            current_setting('harbordesk.tenant_id', true), ''
        )
    );
CREATE POLICY shared_insert ON hd.ticket FOR INSERT TO hd_writer
    WITH CHECK (
        tenant_id = NULLIF(
            current_setting('harbordesk.tenant_id', true), ''
        )
    );
CREATE POLICY shared_update ON hd.ticket FOR UPDATE TO hd_writer
    USING (
        tenant_id = NULLIF(
            current_setting('harbordesk.tenant_id', true), ''
        )
    )
    WITH CHECK (
        tenant_id = NULLIF(
            current_setting('harbordesk.tenant_id', true), ''
        )
    );
CREATE POLICY shared_delete ON hd.ticket FOR DELETE TO hd_writer
    USING (
        tenant_id = NULLIF(
            current_setting('harbordesk.tenant_id', true), ''
        )
    );

-- Pattern B: separate non-inheriting login roles, fixed mapping in policy.
-- The credential broker must select the right login; roles must remain
-- disjoint. Explicit checks cover old visibility and new row ownership.
CREATE POLICY fixed_north ON hd.ticket FOR ALL TO hd_north
    USING (tenant_id = 'north')
    WITH CHECK (tenant_id = 'north');
CREATE POLICY fixed_south ON hd.ticket FOR ALL TO hd_south
    USING (tenant_id = 'south')
    WITH CHECK (tenant_id = 'south');
RESET ROLE;
