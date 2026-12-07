# Sprint 3 Test Data Assumptions: Departments, Jobs, Employees and Job History

**Status:** written by the DB Admin before the Sprint 3 test cases exist. Testers can follow this as it is. If a test needs data that is not listed here, ask the DB Admin to add it.

**Applies to:** S3-TST-01 (department and job), S3-TST-02 (employee), S3-TST-03 (job history), S3-TST-04 (salary visibility and HR rights), S3-TST-05 (regression).

---

## 1. What data exists

| Part | What it is |
|---|---|
| **Sample data** | The original HOPE sample data: 32 employees (`00001` to `00032`), 8 departments, 14 jobs and 54 job history rows dated 2010 to 2012. Nothing in it is deleted. |
| **Demo data** (S3-DBA-05) | 8 fictional employees (`E0001` to `E0008`), 3 departments (`DP1` to `DP3`), 5 jobs (`DJ01` to `DJ05`) and 11 job history rows. It covers the cases the sample data cannot show. |

## 2. Starting counts

These are the numbers the tabs should show **before anyone changes anything**.

| | Active | Inactive | All |
|---|---|---|---|
| Employees | 39 | 1 | 40 |
| Departments | 10 | 1 | 11 |
| Jobs | 18 | 1 | 19 |
| Job history rows | 63 | 2 | 65 |

- **Admin and Superadmin** see all rows, shaded for the inactive ones, with the Status and Stamp columns and the Active / Inactive / All tabs.
- **User** sees active rows only, with no Status or Stamp columns (guide 3.3).
- **Left the company** is a separate idea from **deleted** (guide 2.3). 7 employees have a separation date: 6 are still active records and 1 (`E0003`) is also deleted. 33 active employees have no separation date.
- 1 active employee, `E0004`, has no job yet.

## 3. Which record to use for which test

### Department tests (S3-TST-01)

| Test | Use | Expected |
|---|---|---|
| Deleted row visible to Admin only | `DP2` Legal Affairs | Inactive for Admin. A User does not see it. |
| Restore | `DP2` | Becomes Active. The stamp starts with `RESTORE`. |
| Delete succeeds | `DP3` Maximum Length Dept. (no one uses it) | The row becomes Inactive |
| Delete blocked | `IT` Information Tech (7 job history rows) | Refused: "7 active job history row(s) still use this department." |
| Delete blocked, a demo department | `DP1` Customer Support | Refused. It is used by the demo job history. |
| Longest allowed values | `DP3` (name 20 characters) | Shows in full. A 21-character name, or a 4-character code, must be refused. |

### Job tests (S3-TST-01)

| Test | Use | Expected |
|---|---|---|
| Deleted row visible to Admin only | `DJ03` Legacy Role | Inactive for Admin. A User does not see it. |
| Restore | `DJ03` | Becomes Active |
| Delete succeeds | `DJ04` Maximum Length Title, or `HRS` HR Specialist (no one uses them) | The row becomes Inactive |
| Delete blocked | `SA1` Sales Agent 1 (13 job history rows) | Refused: "13 active job history row(s) still use this job." |
| Longest allowed values | `DJ04` (description 20 characters) | Shows in full |

### Employee tests (S3-TST-02)

| Test | Use | Expected |
|---|---|---|
| Deleted and left | `E0003` Cruz, Carla (left 2025-12-31, record deleted) | Admin sees it as Inactive with the separation date. A User does not see it. |
| Restore | `E0003` | Becomes Active, and the separation date stays |
| Left, but still an active record | `E0002` Santos, Ben (left 2026-08-31) | Status Active, separation date shown |
| New hire with no job | `E0004` O'Brien-Lee, Dana | Current job shows a dash. Delete succeeds (nothing is attached). |
| Delete blocked | `00001` (2 job history rows, no sales) | Refused: "Cannot delete employee row: 2 active related record(s) still exist." with the breakdown |
| Delete blocked, with sales | `00021` (2 job history rows, 16 sales) | Refused: 18 active related records |
| Delete after removing job history | `E0005` | Refused while it has a job history row. Delete that row first, then the employee succeeds. Restore both afterward. |
| Longest allowed values | `E0007` Longfellowsmith, Bartholomewjohn (surname 15, first name 15) | Shows in full. A 16-character name must be refused. |
| Names with special characters | `E0004` (apostrophe and hyphen), `E0005` (underscore), `E0006` (percent sign) | Show correctly in the list and profile |
| Gender | Any employee | Only `M` or `F` can be chosen |

### Job history tests (S3-TST-03)

| Test | Use | Expected |
|---|---|---|
| A timeline with a future change | `E0001` Reyes, Ana | 3 rows: Support Agent from 2026-01-05, Team Lead from 2026-07-01, **Department Head from 2027-02-01 (future)**. The current job is **Team Lead** until 2027-02-01. |
| A timeline in the sample data | `00007` | 3 rows: Analyst, then Manager (from 2011-01-02), then Vice president (from 2011-03-31) |
| A deleted row | `E0008` Hale, Gus | A deleted row dated 2026-10-01 (salary 1.00, entered by mistake) shows only under the Inactive tab. The current job stays **Team Lead**. |
| Same date, same employee | Add a row for `E0001` dated 2026-07-01 with any job | Refused: "This employee already has a job record starting on that date." |
| A deleted row's date | Add a row for `E0008` dated 2026-10-01 with a **different** job | Accepted (the deleted row freed the date) |
| Same job and date as a deleted row | Add a row for `E0008` dated 2026-10-01 with job `DJ01` | Refused: restore the deleted row instead |
| Restore onto a used date | Restore the `E0008` row of 2026-10-01 after adding another job on that date | Refused |
| Salary of zero | `E0006` Per%cent, Fay (salary 0.00) | Allowed and shown as 0.00 |
| Largest salary | `E0007` Longfellowsmith (salary 99,999,999.99) | Shows in full. Anything larger must be refused. |
| Negative salary | Any employee | Refused |
| Employee with a deleted job history row only | `E0003` | The current job shows a dash |

### Salary visibility and rights tests (S3-TST-04)

Salary may be seen only with the **View Job History** right (`hr.jhView`). These salaries are deliberately distinctive, so a leak is easy to spot:

| Employee | Salaries to look for |
|---|---|
| `E0001` | 31,000.00, **38,500.55**, **41,250.25** |
| `E0005` | **45,678.90** |
| `E0007` | **99,999,999.99** |
| `E0008` | 33,000.00, **36,000.00** |

| Screen | Without View Job History |
|---|---|
| Employee list | No salary column |
| Employee profile header | No salary |
| Job timeline | Hidden, or not available |
| Any export or report | No salary |

The 13 HR rights are: `hr.jobAdd`, `hr.jobEdit`, `hr.jobDelete`, `hr.deptAdd`, `hr.deptEdit`, `hr.deptDelete`, `hr.empAdd`, `hr.empEdit`, `hr.empDelete`, `hr.jhView`, `hr.jhAdd`, `hr.jhEdit`, `hr.jhDelete`.

### Search tests (S3-TST-02)

The search looks at employee number, last name and first name.

| Search for | Active (User) | All (Admin) | Notes |
|---|---|---|---|
| `reyes` | 1 | 1 | `E0001` |
| `smith` | 3 | 3 | Includes `Longfellowsmith`. Capitals must not matter. |
| `ana` | 2 | 2 | Ana and Dana |
| `o'brien` | 1 | 1 | The apostrophe must not break the search |
| `%` | **1** | **1** | Only `Per%cent`. Many rows means the app treats `%` as a wildcard, which is a bug. |
| `_` | **1** | **1** | Only `Under_score`. Many rows means a bug. |
| `cruz` | **0** | **1** | `E0003` is deleted, so only an Admin finds it |
| `e000` | 7 | 8 | The demo employees. `E0003` is deleted. |
| `zzzz` | 0 | 0 | The empty result message |

These counts assume the search covers employee number, last name and first name. If the Developers search other columns, the counts change, so check with them.

## 4. Assumptions to follow

1. **Starting state.** Tests begin from the counts in section 2. If a count is different, someone changed the data. Ask the DB Admin before reporting a bug.
2. **Leave things as you found them.** After a delete test, restore the record. After a restore test, delete it again.
3. **Nothing can be removed from the database.** Deleting only hides a row. Anything a Tester creates stays forever, so create as little as possible, and start the name of test records with `TEST` (for example an employee called `TEST Employee`).
4. **Most sample data cannot be deleted.** All 32 sample employees and all 8 sample departments are in use. Use the demo rows above for delete success tests.
5. **An employee who has made sales can never be deleted.** 14 sample employees have sales. To record that someone left, use the separation date.
6. **"Today" is Philippine time.** `E0001` has a job change dated 2027-02-01. Until that date the current job is Team Lead. After it, the expected value becomes Department Head.
7. **The sample dates are old** (2010 to 2012). For those employees the current job is the last row listed.
8. **The database does not check** that a job history date falls after the hire date or before the separation date. If a screen should enforce this, it is a Developer rule, so check the screen's description before reporting it.
9. **Who changed a record.** The stamp of an untouched demo row says `system`. After a Tester changes a record, the stamp shows that tester's email.
10. **Test accounts.** Use a Superadmin or Admin account to see everything. For rights tests, create a User, approve it, set its password, and tick only the rights under test in the Rights dialog.
11. **Linking an account to an employee** has no screen in Sprint 3. The DB Admin tests that a linked employee is protected from deletion.
12. **Error messages.** A blocked delete or a refused job history row must show a reason in plain words. A silent failure is a bug.
13. **Not covered yet.** Sales, payments and reports have their own test data in later sprints.

## 5. Ask for more

If a test needs a case that is not listed (for example an employee with ten job history rows, or a second deleted department), tell the DB Admin what the case is and why. A small addition can be made.
