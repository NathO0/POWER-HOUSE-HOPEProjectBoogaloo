-- S3-DBA-06: indexes for the employee list search.
--
-- The employee list (S3-DEV-03) searches "as you type" with ILIKE '%text%' on employee number, last name and
-- first name. Same idea as the customer and product search (S2-DBA-01): a trigram index on every searched column,
-- because PostgreSQL can only use the indexes for an OR if every column in it has one.
-- Needs the pg_trgm extension from S2-DBA-01.
--
-- Not added on purpose:
--   * Department and job lists: tiny tables with no search.
--   * Job history lookups: already covered by the primary key and by jobhistory_empno_effdate_uq (S3-DBA-02);
--     the delete-check lookups got their indexes in S3-DBA-04.
--   * Sorting by name: the employee table is small. Add one later if a performance check shows it is needed.
-- Run db/test_search_performance.py to check these indexes are used, and look at index usage after a few weeks
-- (see the S2-DBA-06 addendum): an index nobody uses can be dropped.

CREATE INDEX employee_empno_trgm_ix     ON employee USING gin (empno     extensions.gin_trgm_ops);
CREATE INDEX employee_lastname_trgm_ix  ON employee USING gin (lastname  extensions.gin_trgm_ops);
CREATE INDEX employee_firstname_trgm_ix ON employee USING gin (firstname extensions.gin_trgm_ops);
