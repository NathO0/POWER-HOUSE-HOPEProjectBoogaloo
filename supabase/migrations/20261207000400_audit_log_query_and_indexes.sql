-- S4-DBA-04: Audit log indexes, summary view, and parameterized filter query
-- Supports the Superadmin Audit Log Viewer (S4-DEV-08).

-- 1. Indexes for common filter & sort patterns on audit_log
CREATE INDEX IF NOT EXISTS audit_log_action_at_ix
    ON public.audit_log USING btree (action_at DESC, audit_id DESC);

CREATE INDEX IF NOT EXISTS audit_log_table_action_at_ix
    ON public.audit_log USING btree (table_name, action_at DESC);

CREATE INDEX IF NOT EXISTS audit_log_action_action_at_ix
    ON public.audit_log USING btree (action, action_at DESC);

CREATE INDEX IF NOT EXISTS audit_log_action_by_trgm_ix
    ON public.audit_log USING gin (action_by extensions.gin_trgm_ops);

CREATE INDEX IF NOT EXISTS audit_log_record_key_trgm_ix
    ON public.audit_log USING gin (record_key extensions.gin_trgm_ops);

-- 2. Read-friendly view with Manila local timestamp and list of changed columns
CREATE OR REPLACE VIEW public.audit_log_view AS
SELECT
    a.audit_id,
    a.table_name,
    a.action,
    a.record_key,
    a.action_by,
    a.action_at,
    to_char(a.action_at AT TIME ZONE 'Asia/Manila', 'YYYY-MM-DD HH12:MI:SS AM') AS action_at_manila,
    CASE
        WHEN a.action = 'EDIT' AND a.old_values IS NOT NULL AND a.new_values IS NOT NULL THEN
            COALESCE(
                (
                    SELECT array_agg(n.key ORDER BY n.key)
                    FROM jsonb_each(a.new_values) n
                    WHERE n.key <> 'stamp'
                      AND (a.old_values -> n.key) IS DISTINCT FROM n.value
                ),
                ARRAY[]::text[]
            )
        ELSE ARRAY[]::text[]
    END AS changed_fields,
    a.old_values,
    a.new_values
FROM public.audit_log a;

COMMENT ON VIEW public.audit_log_view IS
    'Audit log entries enriched with Asia/Manila timestamp formatting and changed_fields array for EDIT actions.';

-- 3. Parameterized filter & pagination function for the Superadmin Audit Log Viewer
CREATE OR REPLACE FUNCTION public.search_audit_log(
    p_table_name  text    DEFAULT NULL,
    p_action      text    DEFAULT NULL,
    p_action_by   text    DEFAULT NULL,
    p_search      text    DEFAULT NULL,
    p_start_date  date    DEFAULT NULL,
    p_end_date    date    DEFAULT NULL,
    p_limit       integer DEFAULT 50,
    p_offset      integer DEFAULT 0
)
RETURNS TABLE(
    audit_id         bigint,
    table_name       character varying,
    action           character varying,
    record_key       character varying,
    action_by        character varying,
    action_at        timestamp with time zone,
    action_at_manila text,
    changed_fields   text[],
    old_values       jsonb,
    new_values       jsonb,
    total_count      bigint
)
LANGUAGE sql
STABLE
AS $$
    WITH filtered AS (
        SELECT v.*
        FROM public.audit_log_view v
        WHERE (NULLIF(TRIM(p_table_name), '') IS NULL OR v.table_name = TRIM(p_table_name))
          AND (NULLIF(TRIM(p_action), '')     IS NULL OR v.action = UPPER(TRIM(p_action)))
          AND (NULLIF(TRIM(p_action_by), '')  IS NULL OR v.action_by ILIKE '%' || TRIM(p_action_by) || '%')
          AND (
              NULLIF(TRIM(p_search), '') IS NULL
              OR v.record_key ILIKE '%' || TRIM(p_search) || '%'
              OR v.action_by  ILIKE '%' || TRIM(p_search) || '%'
              OR v.table_name ILIKE '%' || TRIM(p_search) || '%'
          )
          AND (p_start_date IS NULL OR (v.action_at AT TIME ZONE 'Asia/Manila')::date >= p_start_date)
          AND (p_end_date   IS NULL OR (v.action_at AT TIME ZONE 'Asia/Manila')::date <= p_end_date)
    )
    SELECT
        f.audit_id,
        f.table_name,
        f.action,
        f.record_key,
        f.action_by,
        f.action_at,
        f.action_at_manila,
        f.changed_fields,
        f.old_values,
        f.new_values,
        COUNT(*) OVER () AS total_count
    FROM filtered f
    ORDER BY f.action_at DESC, f.audit_id DESC
    LIMIT LEAST(GREATEST(COALESCE(p_limit, 50), 1), 500)
    OFFSET GREATEST(COALESCE(p_offset, 0), 0);
$$;

COMMENT ON FUNCTION public.search_audit_log(text, text, text, text, date, date, integer, integer) IS
    'Filtered, paginated audit log search (in Asia/Manila dates) returning total_count for pagination.';

-- 4. Lock down direct PostgREST public API access
REVOKE ALL ON TABLE public.audit_log_view FROM anon, authenticated;
REVOKE ALL ON FUNCTION public.search_audit_log(text, text, text, text, date, date, integer, integer) FROM PUBLIC, anon, authenticated;