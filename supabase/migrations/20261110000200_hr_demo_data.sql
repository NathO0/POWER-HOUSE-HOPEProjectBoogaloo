-- S3-DBA-05: HR demo data (departments, jobs, employees, job history).
--
-- The 32 employees, 8 departments, 14 jobs and 54 job history rows from the sample data (S1-DBA-02) stay as the base.
-- That data has no deleted rows, almost nothing that can be deleted, no employee without a job, no future-dated
-- job change, no employee with a deleted job history row, and no special characters in names.
-- This file adds the small set of rows needed to show and test those cases. Codes start with E (employees),
-- DP (departments) and DJ (jobs) so they are easy to tell apart from the sample data.
--
-- All names are fictional. Salaries are deliberately distinctive (for example 38500.55) so a Tester can spot one
-- showing on a screen that should not show it (S3-DEV-08). No sales and no accounts are added.
-- Rows can never be hard-deleted, so keep this set small. Needs S3-DBA-02 and S3-DBA-04 applied first
-- (the job history dates below respect the one-job-per-date rule).
-- Safe to run again: existing rows are left alone.
-- Dates are fixed. E0001 has a job change dated 2027-02-01; before that date E0001's current job is DJ02.

-- Label the rows like the sample data ("ADD system ...")
SELECT set_config('app.username', 'system', true);

-- Departments (DP2 is deleted below, for the Restore demo; DP3 is unused, so it can be deleted)
INSERT INTO department (deptcode, deptname) VALUES
    ('DP1', 'Customer Support'),
    ('DP2', 'Legal Affairs'),
    ('DP3', 'Maximum Length Dept.')
ON CONFLICT DO NOTHING;

-- Jobs (DJ03 is deleted below; DJ04 is unused, so it can be deleted)
INSERT INTO job (jobcode, jobdesc) VALUES
    ('DJ01', 'Support Agent'),
    ('DJ02', 'Team Lead'),
    ('DJ03', 'Legacy Role'),
    ('DJ04', 'Maximum Length Title'),
    ('DJ05', 'Department Head')
ON CONFLICT DO NOTHING;

-- Employees (E0003 has left AND is deleted, like the guide's E-004; E0002 has left but is not deleted;
-- E0004 is a new hire with no job yet)
INSERT INTO employee (empno, lastname, firstname, gender, birthdate, hiredate, sepdate) VALUES
    ('E0001', 'Reyes', 'Ana', 'F', '1992-03-14', '2026-01-05', NULL),
    ('E0002', 'Santos', 'Ben', 'M', '1989-11-02', '2025-06-02', '2026-08-31'),
    ('E0003', 'Cruz', 'Carla', 'F', '1987-07-21', '2024-03-11', '2025-12-31'),
    ('E0004', 'O''Brien-Lee', 'Dana', 'M', '1995-05-30', '2026-02-16', NULL),
    ('E0005', 'Under_score', 'Eli', 'M', '1993-09-09', '2026-03-02', NULL),
    ('E0006', 'Per%cent', 'Fay', 'F', '1990-12-25', '2026-03-02', NULL),
    ('E0007', 'Longfellowsmith', 'Bartholomewjohn', 'M', '1985-01-17', '2026-04-01', NULL),
    ('E0008', 'Hale', 'Gus', 'M', '1991-08-08', '2026-01-12', NULL)
ON CONFLICT DO NOTHING;

-- Job history. The first row of each employee starts on the hire date.
INSERT INTO jobhistory (empno, jobcode, effdate, salary, deptcode) VALUES
    ('E0001', 'DJ01', '2026-01-05', 31000.00, 'DP1'),
    ('E0001', 'DJ02', '2026-07-01', 38500.55, 'DP1'),
    ('E0001', 'DJ05', '2027-02-01', 41250.25, 'DP1'),
    ('E0002', 'DJ01', '2025-06-02', 29500.00, 'DP1'),
    ('E0003', 'DJ01', '2024-03-11', 28000.00, 'DP1'),
    ('E0005', 'DJ01', '2026-03-02', 45678.90, 'DP1'),
    ('E0006', 'DJ01', '2026-03-02', 0.00, 'DP1'),
    ('E0007', 'DJ02', '2026-04-01', 99999999.99, 'DP1'),
    ('E0008', 'DJ01', '2026-01-12', 33000.00, 'DP1'),
    ('E0008', 'DJ02', '2026-05-01', 36000.00, 'DP1'),
    ('E0008', 'DJ01', '2026-10-01', 1.00, 'DP1')
ON CONFLICT DO NOTHING;

-- Soft-deleted demo rows. The delete rules (S2-DBA-04, S3-DBA-04) allow these: a row can be deleted only after
-- everything that points to it is deleted, so the job history rows go first.
UPDATE jobhistory SET is_deleted = TRUE WHERE empno = 'E0003';                                  -- E0003's only job row
UPDATE jobhistory SET is_deleted = TRUE WHERE empno = 'E0008' AND effdate = '2026-10-01';       -- a row entered by mistake
UPDATE employee   SET is_deleted = TRUE WHERE empno = 'E0003';
UPDATE department SET is_deleted = TRUE WHERE deptcode = 'DP2';
UPDATE job        SET is_deleted = TRUE WHERE jobcode = 'DJ03';
