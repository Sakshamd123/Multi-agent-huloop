-- db-change-agent: core Supabase/Postgres schema.
-- Run this against the SAME Supabase project that hosts the demo-microservices
-- schema (orders / refunds / inventory), since the triggers below attach
-- directly to those tables.

-- ============================================================
-- 1. Agent-facing tables
-- ============================================================

CREATE TABLE IF NOT EXISTS change_events (
    id              BIGSERIAL PRIMARY KEY,
    table_name      TEXT NOT NULL,
    op              TEXT NOT NULL DEFAULT 'DDL', -- DDL only: schema/integrity changes, not row data
    diff_json       JSONB NOT NULL,
    status          TEXT NOT NULL DEFAULT 'pending',
                    -- pending | analyzing | awaiting_decision | accepted | rejected | merged | reverted
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS impact_reports (
    id                  BIGSERIAL PRIMARY KEY,
    change_event_id     BIGINT NOT NULL REFERENCES change_events(id),
    affected_services   JSONB NOT NULL,   -- e.g. [{"service": "refunds-service", "file": "db.py", "line": 14}]
    summary_text        TEXT NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS decisions (
    id                  BIGSERIAL PRIMARY KEY,
    change_event_id     BIGINT NOT NULL REFERENCES change_events(id),
    decision            TEXT NOT NULL,   -- accepted | rejected
    decided_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_by          TEXT             -- email address from the signed link, best-effort
);

CREATE TABLE IF NOT EXISTS pr_status (
    id                  BIGSERIAL PRIMARY KEY,
    change_event_id     BIGINT NOT NULL REFERENCES change_events(id),
    repo                TEXT NOT NULL,
    pr_number           INTEGER,
    merged_at           TIMESTAMPTZ
);

-- LangGraph's PostgresSaver creates its own checkpoint tables automatically
-- on first run (checkpoints, checkpoint_writes, checkpoint_blobs) -- no DDL
-- needed here for that.

-- ============================================================
-- 2. Schema (DDL) / integrity change capture
-- ============================================================
-- Only schema-integrity-affecting DDL is monitored (column add/drop/type
-- change, constraint add/drop, table create/drop) -- row-level data edits
-- are intentionally NOT captured. A DML change to a value doesn't break a
-- dependent service's code; a dropped column or a new NOT NULL constraint
-- does. `sql_text` captures the literal statement so the Impact Analysis
-- Agent can pull out the specific column touched (see
-- app/agents/impact_analysis.py), not just "something changed on orders".

CREATE OR REPLACE FUNCTION log_ddl_event() RETURNS event_trigger AS $$
DECLARE
    obj RECORD;
BEGIN
    FOR obj IN SELECT * FROM pg_event_trigger_ddl_commands() LOOP
        -- Skip db-change-agent's own tables (change_events, impact_reports,
        -- decisions, pr_status) and LangGraph's internal checkpoint tables --
        -- only DDL on the monitored demo schema should be captured.
        CONTINUE WHEN obj.object_identity SIMILAR TO
            'public\.(change_events|impact_reports|decisions|pr_status|checkpoint%)%';

        INSERT INTO change_events (table_name, op, diff_json)
        VALUES (
            obj.object_identity,
            'DDL',
            jsonb_build_object(
                'command_tag', obj.command_tag,
                'object_type', obj.object_type,
                'sql_text', current_query()
            )
        );
    END LOOP;
END;
$$ LANGUAGE plpgsql;

DROP EVENT TRIGGER IF EXISTS ddl_change_capture;
CREATE EVENT TRIGGER ddl_change_capture
    ON ddl_command_end
    WHEN TAG IN ('ALTER TABLE', 'CREATE TABLE', 'DROP TABLE')
    EXECUTE FUNCTION log_ddl_event();

-- ============================================================
-- 3. Realtime (optional, replaces polling)
-- ============================================================
-- In the Supabase dashboard, enable Realtime on `change_events` so the
-- FastAPI backend can subscribe to new rows via Supabase's websocket
-- client instead of polling -- this is what makes the capture path a
-- genuine (if lightweight) CDC pipeline rather than a batch job.
