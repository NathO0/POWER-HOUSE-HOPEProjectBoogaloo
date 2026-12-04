-- S3-DBA-01: employee current job and department.
--
-- employee_job_as_of(empno, date)
--   The job and department that apply to one employee on a date: the newest job history row whose effective
--   date is on or before that date, ignoring soft-deleted rows. Returns no row when the employee has no job
--   history yet on that date. A change dated in the future is ignored until its date arrives.
--   With no date given it uses today in the Philippines (Asia/Manila), because the database clock runs on UTC.
--   If two rows ever share an effective date, the one with the higher job code wins, so the result is always the
--   same (S3-DBA-02 will stop such duplicates from being saved).
--
-- employee_current_job (view)
--   Active employees with their job and department today. job columns are NULL for an employee with no job
--   history yet. An employee who has left (separation date) still shows the last job held.
--   Salary is NOT included on purpose: salary belongs to the job history and is shown only to users with the
--   View Job History right (S3-DEV-08). Admins who need deleted employees use the employee table and call
--   employee_job_as_of() themselves.

CREATE OR REPLACE FUNCTION employee_job_as_of(
    p_empno VARCHAR,
    p_date  DATE DEFAULT (now() AT TIME ZONE 'Asia/Manila')::date
) RETURNS TABLE (jobcode VARCHAR, jobdesc VARCHAR, deptcode VARCHAR, deptname VARCHAR, effdate DATE)
LANGUAGE sql STABLE AS $$
    SELECT jh.jobcode, j.jobdesc, jh.deptcode, d.deptname, jh.effdate
      FROM jobhistory jh
      LEFT JOIN job        j ON j.jobcode  = jh.jobcode
      LEFT JOIN department d ON d.deptcode = jh.deptcode
     WHERE jh.empno = p_empno
       AND jh.effdate <= p_date
       AND NOT jh.is_deleted
     ORDER BY jh.effdate DESC, jh.jobcode DESC
     LIMIT 1;
$$;

CREATE VIEW employee_current_job AS
SELECT e.empno, e.lastname, e.firstname, e.gender, e.birthdate, e.hiredate, e.sepdate,
       cj.jobcode, cj.jobdesc, cj.deptcode, cj.deptname, cj.effdate AS job_since
  FROM employee e
  LEFT JOIN LATERAL employee_job_as_of(e.empno) cj ON TRUE
 WHERE NOT e.is_deleted;

-- Keep Supabase's automatic public API away from the new objects (same approach as the other migrations).
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
        REVOKE ALL ON FUNCTION employee_job_as_of(VARCHAR, DATE) FROM PUBLIC, anon, authenticated;
        REVOKE ALL ON TABLE employee_current_job FROM anon, authenticated;
    END IF;
END;
$$;
