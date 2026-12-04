-- S3-DBA-02: job history validation (no duplicate effective dates).
--
-- An employee can have only ONE active job history row on a given effective date.
-- Before this, the primary key (empno, jobcode, effdate) allowed the same employee to have two different jobs
-- starting on the same date, which makes "the current job" ambiguous (see employee_job_as_of, S3-DBA-01).
--
-- The rule ignores soft-deleted rows, so deleting a row frees its date. A database error then names the rule:
--   error code 23505, constraint name jobhistory_empno_effdate_uq
--   (restoring a deleted row, or editing a row's date, onto a date another active row already uses also fails)
-- Note that the primary key still includes deleted rows: a new row with the SAME job and date as a deleted row
-- fails on jobhistory_pkey. The screen should restore or edit the deleted row instead.
--
-- Also serves the lookup in employee_job_as_of(): the newest active row for an employee on or before a date.

-- If some employee already has two active rows on one date, say which, instead of a cryptic index error.
DO $$
DECLARE
    r RECORD;
    v TEXT := '';
BEGIN
    FOR r IN SELECT empno, effdate, count(*) AS n
               FROM jobhistory
              WHERE NOT is_deleted
              GROUP BY empno, effdate
             HAVING count(*) > 1
              ORDER BY empno, effdate
    LOOP
        v := v || format(E'\n  employee %s on %s (%s rows)', r.empno, r.effdate, r.n);
    END LOOP;
    IF v <> '' THEN
        RAISE EXCEPTION E'Cannot add the rule: these employees have more than one active job history row on the same date. Correct or soft-delete the extra rows first:%', v;
    END IF;
END;
$$;

CREATE UNIQUE INDEX jobhistory_empno_effdate_uq ON jobhistory (empno, effdate) WHERE NOT is_deleted;
