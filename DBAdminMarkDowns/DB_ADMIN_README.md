## 1. What you need first

| Tool | Check it works | Download |
|---|---|---|
| Git | `git --version` | https://git-scm.com |
| Python 3.10 or newer | `python --version` | https://www.python.org |
| A GitHub account with access to this repo | You accepted the collaborator invite | https://github.com |
| A code editor (VS Code recommended) | | https://code.visualstudio.com |

You also need the **database password** from the DB Admin (see step 5). It is never posted in the repo or in group chats.


## 2. Get the code

Message the SCRUM Master for details.

## 3. Create your Python environment

A virtual environment keeps this project's packages separate from the rest of your computer.

**Windows (Git Bash or PowerShell)**
```bash
python -m venv .venv
.venv\Scripts\activate
```


You should now see `(.venv)` at the start of your terminal line. Then install the packages:

```bash
pip install -r requirements.txt
```

You must activate the environment (the `activate` line) every time you open a new terminal.


## 4. Create your `.env` file

The `.env` file holds your private connection string. It lives only on your computer and is **never** committed to GitHub (it is listed in `.gitignore`).

1. Copy the template:
   - Windows PowerShell: `copy .env.example .env`
2. Open `.env` in your editor. It contains one line:
   ```
   DATABASE_URL=postgresql://postgres.YOUR_PROJECT_REF:YOUR_PASSWORD@aws-0-YOUR_REGION.pooler.supabase.com:5432/postgres
   ```
3. Replace the placeholders with the real values (ask the DB Admin for the full string, or see step 5).

**Rules for this line**
- No spaces around `=` and no quotes around the value.
- Do not keep the square brackets from Supabase's template (`[YOUR-PASSWORD]` is replaced entirely by the password).
- Make sure the file is named exactly `.env` (not `.env.txt`).


## 5. Where to get the connection string

The DB Admin owns the Supabase project. Ask them for the **Session pooler** connection string and the database password through a private channel (a password manager or a private message).

For the DB Admin: in the Supabase dashboard click **Connect**, choose **Session pooler**, and copy the string. Use the *Session pooler*, **not** *Direct connection*. The direct connection only works over IPv6, which many home and school networks do not support, and it fails with confusing timeout errors.


## 6. Check your connection and apply the migrations

```bash
python db/migrate.py status
```

This lists every migration file as `applied` or `PENDING` and changes nothing. If you see the list, your connection works.

To apply everything that is pending:

```bash
python db/migrate.py
```

Run it again any time after you `git pull`. It is safe to run repeatedly: files that were already applied are skipped.

**What the script does**
1. Reads `DATABASE_URL` from your `.env`.
2. Finds the files in `supabase/migrations/` and sorts them by name.
3. Checks which ones the database has already recorded as done.
4. Runs each new file in order. Each file runs as a single all-or-nothing transaction, so a failed file leaves nothing half-applied.
5. Records every applied file in `supabase_migrations.schema_migrations`.


## 7. How to change the database

All database changes go through a migration file and a pull request. **Do not change tables by hand in the Supabase dashboard.**

1. Make sure you are up to date:
   ```bash
   git checkout main
   git pull
   python db/migrate.py
   ```
2. Create a branch named after your task:
   ```bash
   git checkout -b s1-dba-02-base-tables
   ```
3. Add a new file in `supabase/migrations/` named:
   ```
   YYYYMMDDHHMMSS_what_it_does.sql
   ```
   - The timestamp uses **24-hour time**, with no dashes, colons or spaces.
   - Example: `20261029153000_create_app_user.sql` means 29 Oct 2026, 3:30:00 PM.
   - The number must be **larger** than every existing file, so it runs last.
   - Use lowercase letters, numbers and underscores in the description.
4. Write your SQL in the file, then test it:
   ```bash
   python db/migrate.py
   ```
5. Commit, push and open a pull request:
   ```bash
   git add .
   git commit -m "S1-DBA-02: create base tables"
   git push -u origin s1-dba-02-base-tables
   ```
   Then open the pull request on GitHub, add the PR link to the sprint task sheet, and ask a teammate to review.

Golden rules

- **Never edit a migration file after it has been merged.** The database already recorded it as done and will not run it again. Fix mistakes by adding a **new** migration.
- **Never reuse a timestamp** or add a file with an older timestamp than existing ones.
- **No passwords, tokens or real personal data** in any file in the repo.
- **One task = one pull request.**


## 8. Never commit secrets

- `.env` must never appear in `git status`. Check before every commit.
- If a password was committed or pushed by mistake: tell the DB Admin immediately. The password must be reset in Supabase (Project Settings → Database → Reset database password) even if you delete the file afterward, because it stays in Git history.


## 9. Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| `DATABASE_URL is missing` | `.env` does not exist, is misnamed (`.env.txt`), or is not in the repo's top folder. |
| Connection **timeout** or "network is unreachable" | You are using the Direct connection string. Switch to the **Session pooler** string. |
| `password authentication failed` | Wrong password, brackets left in, special characters not encoded, or a stale `.env` after a password reset. |
| `could not translate host name` | Typo in the host part, or no internet connection. |
| `Bad file name(s)` | A migration is not named `YYYYMMDDHHMMSS_description.sql` (14 digits, then `_`, then lowercase text). |
| `FAILED on <file>` | There is an error in that SQL file. Nothing from it was applied. Fix the file (if it is not yet merged) and run again. |
| `ModuleNotFoundError: psycopg2` or `dotenv` | The virtual environment is not active, or you skipped `pip install -r requirements.txt`. |
| `python` is not recognized | Python is not installed or not on your PATH. On Mac/Linux try `python3`. |
| `.env` shows up in `git status` | `.gitignore` is missing the `.env` line. Add it, then run `git rm --cached .env`. |


## 10. Project layout 
### Note: This layout encompasses what files is made by the DB Admin

```
power-house-hopeproject/
├── app/                                                         # Python web application (routes, auth, RBAC, templates, static)
├── db/                                                          # DB Admin CLI utilities and automated verification scripts
│   ├── migrate.py                                               # Sequential transactional migration runner (status / apply)
│   ├── issue_set_password_links.py                              # One-time SHA-256 token generator for initial superadmin passwords
│   ├── test_audit_user.py                                       # Automated audit_user() & transaction-local session test
│   ├── test_search_performance.py                               # Synthetic 25k–75k row index benchmark (Customer, Product, HR)
│   └── backup_restore.py                                        # Safe pg_dump / pg_restore wrapper with row-count verification
├── DBAdminMarkDowns/                                            # DB Admin & cross-role SQL reference manuals
│   ├── DB_ADMIN_README.md                                       # Master setup guide + Addenda S1-DBA-03 through S4-DBA-06
│   ├── SPRINT2_TEST_DATA_ASSUMPTIONS.md
│   └── SPRINT3_TEST_DATA_ASSUMPTIONS_S3-DBA-05.md
├── docs/                                                        # Sprint planning and test documentation
├── Tester/                                                      # QA test plans and execution checklists
├── supabase/migrations/                                         # 27 sequential, immutable SQL migrations (Sprints 1–4)
│   ├── 20261026000100_enable_extensions.sql                     # S1-DBA-01
│   ├── 20261031000100_hope_base_tables.sql                      # S1-DBA-02
│   ├── 20261031000200_hope_sample_data.sql                      # S1-DBA-02
│   ├── 20261031000300_hope_audit_soft_delete.sql                # S1-DBA-02
│   ├── 20261031000400_hope_lock_down_public_api.sql             # S1-DBA-02
│   ├── 20261031120100_auth_rights_tables.sql                    # S1-DBA-03
│   ├── 20261031120200_auth_rights_soft_delete_and_lock_down.sql # S1-DBA-03
│   ├── 20261102000200_seed_roles_modules_rights.sql             # S1-DBA-04
│   ├── 20261102000300_password_reset_token_table.sql            # S1-DBA-04
│   ├── 20261102000400_seed_superadmin_accounts.sql              # S1-DBA-05
│   ├── 20261103000100_audit_user_logged_in_name.sql             # S1-DBA-06
│   ├── 20261104000100_customer_product_indexes.sql              # S2-DBA-01
│   ├── 20261104000200_price_as_of.sql                           # S2-DBA-02
│   ├── 20261105000100_require_payterm_and_unit.sql              # S2-DBA-03
│   ├── 20261105000200_child_delete_check_errors.sql             # S2-DBA-04
│   ├── 20261106000100_demo_data_customer_product_price.sql      # S2-DBA-05 
│   ├── 20261109000100_employee_current_job.sql                  # S3-DBA-01
│   ├── 20261109000200_job_history_unique_effdate.sql            # S3-DBA-02
│   ├── 20261109000300_link_app_user_to_employee.sql             # S3-DBA-03
│   ├── 20261110000100_employee_department_job_delete_checks.sql # S3-DBA-04
│   ├── 20261110000200_hr_demo_data.sql                          # S3-DBA-05
│   ├── 20261111000100_employee_search_indexes.sql               # S3-DBA-06
│   ├── 20261112000100_sales_totals_and_line_amounts.sql         # S4-DBA-01
│   ├── 20261113000100_payment_balance_view.sql                  # S4-DBA-02
│   ├── 20261114000100_report_queries_and_views.sql              # S4-DBA-03
│   ├── 20261115000100_audit_log_query_and_indexes.sql           # S4-DBA-04
│   └── 20261116000100_sales_delete_check_detail.sql             # S4-DBA-05
├── .env.example                                                 # Template for DATABASE_URL and RESTORE_DATABASE_URL
├── .gitignore                                                   # Excludes .env, .venv/, and backups/
└── requirements.txt                                             # Python dependencies (psycopg2-binary, python-dotenv, etc.)
```


## 11. Who to ask


Database password, Supabase access, migration problems - DB Admin 
GitHub access, branch rules, pull request templates - Scrum Master 
Anything else - Post it in the GC 

---


## END OF MESSAGE 


---

# ADDENDA (one per task ID)

Each addendum below belongs to **one task** and can be read on its own. New tasks add a new addendum at the bottom.

| Addendum | Task | Migration file(s) | What it covers |
|---|---|---|---|
| [0](#addendum-0-how-to-run-the-examples-all-tasks) | All tasks | n/a | How to run the sample SQL safely |
| [S1-DBA-01](#addendum-s1-dba-01-team-database-setup-migration-runner-and-student-setup-readme) | S1-DBA-01 | `db/migrate.py`, `supabase/migrations/20261026000100_enable_extensions.sql`, `.env.example`, `.gitignore`, `requirements.txt` | Team database, migration runner, setup README |
| [S1-DBA-02](#addendum-s1-dba-02-hope-base-tables-and-sample-data) | S1-DBA-02 | `20261031000100` to `20261031000400` | HOPE base tables, sample data, audit and soft delete, lock-down |
| [S1-DBA-03](#addendum-s1-dba-03-login-and-rights-tables) | S1-DBA-03 | `20261101000100_auth_rights_tables.sql`, `20261101000200_auth_rights_soft_delete_and_lock_down.sql` | `app_user`, `role`, `module`, `permission`, `user_permission` |
| [S1-DBA-04](#addendum-s1-dba-04-password-reset-token-table) | S1-DBA-04 | `20261102000100_password_reset_token.sql` | `password_reset_token` |
| [S1-DBA-05](#addendum-s1-dba-05-seed-data) | S1-DBA-05 | `20261102000200_seed_roles_modules_rights.sql`, `20261102000300_seed_superadmin_accounts.sql`, `db/issue_set_password_links.py` | Roles, modules, the 36 rights, superadmin accounts, one-time set-password links |
| [S1-DBA-06](#addendum-s1-dba-06-logged-in-user-in-the-audit-trail) | S1-DBA-06 | `20261103000100_audit_user_logged_in_name.sql`, `db/test_audit_user.py` | `audit_user()`, `audit_log.action_by`, stamps |
| [S2-DBA-01](#addendum-s2-dba-01-customer-and-product-views-and-indexes) | S2-DBA-01 | `20261104000100_customer_product_indexes.sql` | `customer_active`, `product_active`, search and price indexes |
| [S2-DBA-02](#addendum-s2-dba-02-current-price-as-of-a-given-date) | S2-DBA-02 | `20261104000200_price_as_of.sql` | `price_as_of()`, `product_current_price` |
| [S2-DBA-03](#addendum-s2-dba-03-validation-constraints-payterm-unit) | S2-DBA-03 | `20261105000100_require_payterm_and_unit.sql` | `pay_ck`, `unit_ck`, required `payterm` and `unit` |
| [S2-DBA-04](#addendum-s2-dba-04-child-record-delete-checks-for-customer-and-product) | S2-DBA-04 | `20261105000200_child_delete_check_errors.sql` | `trg_check_children()`, delete-check indexes |
| [S2-DBA-05](#addendum-s2-dba-05-demo-data-for-customer-product-price-history) | S2-DBA-05 | `20261106000100_demo_data_customer_product_price.sql` | Demo customers, products and price history |
| [S2-DBA-06](#addendum-s2-dba-06-search-performance-check-and-index-tuning) | S2-DBA-06 | `db/test_search_performance.py` | Search and price-lookup performance check, index tuning |
| [S3-DBA-01](#addendum-s3-dba-01-employee-current-job-and-department) | S3-DBA-01 | `20261109000100_employee_current_job.sql` | `employee_job_as_of()`, `employee_current_job` |
| [S3-DBA-02](#addendum-s3-dba-02-job-history-validation-no-duplicate-effective-dates) | S3-DBA-02 | `20261109000200_job_history_unique_effdate.sql` | `jobhistory_empno_effdate_uq` |
| [S3-DBA-03](#addendum-s3-dba-03-link-app_userempno-to-employee) | S3-DBA-03 | `20261109000300_link_app_user_to_employee.sql` | `app_user.empno`, `app_user_empno_uq`, `app_user_active` |
| [S3-DBA-04](#addendum-s3-dba-04-child-record-delete-checks-for-employee-department-and-job) | S3-DBA-04 | `20261110000100_employee_department_job_delete_checks.sql` | `trg_check_children()`, HR delete-check indexes |
| [S3-DBA-05](#addendum-s3-dba-05-hr-demo-data) | S3-DBA-05 | `20261110000200_hr_demo_data.sql` | Demo departments, jobs, employees and job history |
| [S3-DBA-06](#addendum-s3-dba-06-indexes-and-backuprestore-script) | S3-DBA-06 | `20261111000100_employee_search_indexes.sql`, `db/test_search_performance.py`, `db/backup_restore.py` | Employee search indexes, extended performance check, backup and restore |
| [S4-DBA-01](#addendum-s4-dba-01-sales-totals-and-line-amounts) | S4-DBA-01 | `20261112000100_sales_totals_and_line_amounts.sql` | `salesdetail_amounts`, `sales_totals`, `sales_total_amount()` |
| [S4-DBA-02](#addendum-s4-dba-02-payment-balance-view) | S4-DBA-02 | `20261113000100_payment_balance_view.sql` | `sales_balances`, `customer_balances`, `sales_balance_amount()`, `payment_transno_ix` |
| [S4-DBA-03](#addendum-s4-dba-03-report-queries-all-7-reports-module-queries) | S4-DBA-03 | `20261114000100_report_queries_and_views.sql` | `rpt_product_master`, `rpt_active_employees`, `rpt_all_employees`, `rpt_employee_job_history`, `rpt_top_customers()`, `rpt_top_products()`, `rpt_top_sales()`, `sales_salesdate_ix` |
| [S4-DBA-04](#addendum-s4-dba-04-audit-log-query-with-filters) | S4-DBA-04 | `20261115000100_audit_log_query_and_indexes.sql` | `audit_log_view`, `search_audit_log()`, 5 `audit_log` indexes |
| [S4-DBA-05](#addendum-s4-dba-05-verify-delete-rules-for-sales-with-details-or-payments) | S4-DBA-05 | `20261116000100_sales_delete_check_detail.sql` | `trg_check_children()` `DETAIL` message for `sales` |
| [S4-DBA-06](#addendum-s4-dba-06-final-db-review-rebuild-from-migrations-backup-docs) | S4-DBA-06 | n/a (verification & docs PR) | Clean-slate migration rebuild drill, final security/schema audit, release backup |
---

## ADDENDUM 0: How to run the examples (all tasks)

The task addenda below use the three ways described here. Read this once.

### Get ready (once, and after every `git pull`)

```bash
git checkout main
git pull
python db/migrate.py status
```

Each task addendum lists the migration files it needs. If a file shows `PENDING`, run `python db/migrate.py`. If it is not listed at all, the DB Admin has not merged it yet.

### Three ways to run an example

**Way 1: Supabase SQL Editor (best for trying things out)**

1. Ask the DB Admin to add you to the Supabase project, then open the dashboard → **SQL Editor** → **New query**.
2. Paste the example **inside `begin;` and `rollback;`** (see the box below).
3. Click **Run**. The result appears in the table at the bottom.

**Way 2: From your own app code (what you will do for real)**

Your Express server already connects with `DATABASE_URL` (S1-DEV-01). Run the same SQL through the connection pool, and pass values as parameters (`$1`, `$2`), never by joining text into the query:

```js
const { rows } = await pool.query(
  'select user_id, email, role_code, account_status from app_user_active where lower(email) = lower($1)',
  ['abcef12345@gmail.com']
);
console.log(rows);
```

**Way 3: Through your own API route**

If your route exists (for example the register route from S1-DEV-02):
```bash
curl -i -X POST http://localhost:3000/api/register -H "Content-Type: application/json" \
  -d '{"firstName":"John","lastName":"Doe","email":"abcef12345@gmail.com"}'
```
Then look at the result with Way 1 (`select * from app_user_active;`).

> **Always test inside a transaction that you roll back.**
> ```sql
> begin;
> -- your test statements here
> rollback;   -- undoes everything, so no test rows are left behind
> ```
> Rows can **never be hard-deleted** in this database (the database refuses `DELETE` and `TRUNCATE`). A test row you commit stays forever, and its email stays taken. If you ran something without `rollback` by mistake, soft-delete it: `update app_user set is_deleted = true where email = '...';`
>
> Changing the *structure* (tables, columns) is still only done through migration files, never in the SQL Editor.

> **Seeing the result of a test.** The SQL Editor may show only the result of the *last* statement, and `rollback;` has no result, so a plain `begin ... rollback` can look empty. For a test that must show you something, use a `do` block that ends with `raise exception '...'`. The exception cancels the transaction by itself (nothing is saved) and the message is your result. The S1-DBA-04 and S1-DBA-06 addenda use this pattern. The Python test scripts in `db/` print their results directly.

## END OF ADDENDUM 0

---

## ADDENDUM S1-DBA-03: Login and rights tables

**Task:** Migration: `app_user` (role, blocked flag), `role`, `module`, rights catalogue, `user_permission` (with soft delete).
**For:** Developers building register, login and the rights dialog.

### Before you start

`python db/migrate.py status` must show these as `applied`:
- `20261101000100_auth_rights_tables.sql`
- `20261101000200_auth_rights_soft_delete_and_lock_down.sql`

### The tables

| Table | What a row is | Key | Filled by |
|---|---|---|---|
| `role` | A role: `superadmin`, `admin`, `user` | `role_code` | S1-DBA-05 (empty until then) |
| `module` | A module: `customer`, `product`, `hr`, `sales`, `reports` | `module_code` | S1-DBA-05 (empty until then) |
| `permission` | One checkbox in the Rights dialog, e.g. `customers.add` | `perm_code` | S1-DBA-05 (the 36 rights) |
| `app_user` | An account that can sign in | `user_id` (automatic) | The Register screen |
| `user_permission` | An action **ticked** for a user | `user_id` + `perm_code` | The Rights dialog |

Until S1-DBA-05 is merged, `role`, `module` and `permission` are empty, and registering fails because `app_user.role_code` points to the `user` role. Use the test setup below.

### 0. Test setup (only until S1-DBA-05 is merged)

Put this at the top of your `begin; ... rollback;` block:

```sql
insert into role (role_code, role_name) values ('user', 'User') on conflict (role_code) do nothing;
insert into role (role_code, role_name) values ('admin', 'Admin') on conflict (role_code) do nothing;
insert into module (module_code, module_name, sort_order) values ('customer', 'Customer Management', 1) on conflict (module_code) do nothing;
insert into permission (perm_code, module_code, perm_name, sort_order)
values ('customers.add', 'customer', 'Add Customer', 1) on conflict (perm_code) do nothing;
```

Once S1-DBA-05 is merged these rows exist for real, and you can delete this block from your test.

### 1. Register a new user

This is what the Register screen does. New accounts are `user` and `pending` by default.

```sql
insert into app_user (email, first_name, last_name, password_hash)
values ('abcef12345@gmail.com', 'John', 'Doe', '<bcrypt-or-argon2-hash-from-your-code>')
returning user_id, email, role_code, account_status;
```

- **Never put a plain-text password here.** Hash it in the app code first (bcrypt or Argon2).
- The Register form has no password field, so a real registration leaves `password_hash` out. It stays empty until the user sets a password.
- The same email in any capital letters counts as a duplicate, so `A@x.com` and `a@x.com` collide.
- Do not fill in `is_deleted` or `stamp`. The database does it for you.

### 2. Log in (look up an account)

```sql
select user_id, password_hash, role_code, account_status, is_blocked
from app_user
where lower(email) = lower('abcef12345@gmail.com')
  and not is_deleted;
```

Compare the password against `password_hash` **in your code**. Refuse the login if `is_blocked` is true or `account_status` is not `active`.

### 3. Activate, promote, block

```sql
-- Approve a pending account
update app_user set account_status = 'active'
where lower(email) = lower('abcef12345@gmail.com');

-- Promote to admin (only an existing admin or superadmin may do this)
update app_user set role_code = 'admin'
where lower(email) = lower('abcef12345@gmail.com');

-- Block, then unblock
update app_user set is_blocked = true
where lower(email) = lower('abcef12345@gmail.com');

update app_user set is_blocked = false
where lower(email) = lower('abcef12345@gmail.com');
```

### 4. Tick (grant) a right

The right must already exist in `permission` (see step 0 for testing).

```sql
insert into user_permission (user_id, perm_code)
select user_id, 'customers.add' from app_user
where lower(email) = lower('abcef12345@gmail.com')
on conflict (user_id, perm_code) do update set is_deleted = false;
```

The `on conflict` part means: if the right was unticked before (soft-deleted), tick it again instead of failing.

### 5. Untick (revoke) a right

This is a **soft delete**: the row stays, and the stamp records who removed it.

```sql
update user_permission set is_deleted = true
where perm_code = 'customers.add'
  and user_id = (select user_id from app_user where lower(email) = lower('abcef12345@gmail.com'));
```

Ticking it again (step 4) restores it.

### 6. Read what a user may do

```sql
select p.perm_code
from user_permission up
join permission p on p.perm_code = up.perm_code
where up.user_id = 1 and not up.is_deleted;
```

Replace `1` with the real `user_id`. In app code, pass it as a parameter (`$1`), never by pasting text into the query.

### 7. List accounts for the User Management screen

```sql
select user_id, email, first_name, last_name, role_code, account_status, is_blocked, stamp
from app_user_active
order by last_name;
```

`app_user_active` hides deleted accounts and never includes `password_hash`.

### Common errors (S1-DBA-03)

| Error says | Cause |
|---|---|
| duplicate key ... `app_user_email_uq` | That email is already registered (capitals do not matter). |
| violates foreign key ... `role` / `permission` / `module` | The role, right or module code does not exist yet. Check the spelling, and whether S1-DBA-05 is merged (or use step 0). |
| violates check constraint `account_status_ck` | `account_status` must be exactly `pending` or `active`. |
| the database refuses a delete | Hard deletes are blocked on purpose. Set `is_deleted = true` instead. |
| `permission denied` or empty results from the Supabase API | These tables are closed to Supabase's public API on purpose. Always go through the app's server connection (`DATABASE_URL`). |

### Rules (S1-DBA-03)

- Passwords are stored **only as hashes**. Audit logging for these tables is added later (S1-DBA-06), and it must keep hashes out of the log.
- Never add real people's data to these tables in a migration file or in the repo. The one exception is the team's own superadmin list in S1-DBA-05 (name and email only, never a password).
- Permanent starting data (roles, modules, the 36 rights, the first superadmin accounts) belongs in the S1-DBA-05 migration, not typed by hand.
- Rights are checked on the **server** for every request. Hiding a button is only a courtesy.

## END OF ADDENDUM S1-DBA-03

---

## ADDENDUM S1-DBA-04: Password reset token table

**Task:** Migration: password reset token table (hashed, expiry, used flag).
**For:** Developers building reset password (S1-DEV-04) and the set-password link for a first login.

### Before you start

- Complete the S1-DBA-03 addendum prerequisites first. This table points to `app_user`.
- `python db/migrate.py status` must show `20261102000100_password_reset_token.sql` as `applied`.

### The table

`password_reset_token`: one row per emailed link.

| Column | Meaning |
|---|---|
| `token_id` | Automatic number |
| `user_id` | The account the link belongs to |
| `token_hash` | **Hash** of the token (SHA-256, 64 hex characters), unique. The real token is never stored. |
| `purpose` | `reset` (forgot password, the default) or `set_password` (first-time link for a new account) |
| `created_at`, `expires_at` | When it was made and when it stops working |
| `is_used`, `used_at` | The used flag: a link works only once |
| `is_deleted`, `stamp` | Filled by the database, like every other table |

### 1. Make a token in your code

The database stores only the **hash**. The real token goes in the emailed link and nowhere else:

```js
const crypto = require('crypto');
const token = crypto.randomBytes(32).toString('hex');                    // goes in the emailed link
const hash  = crypto.createHash('sha256').update(token).digest('hex');   // goes in the database
```

### 2. Store it and use it (test in the SQL Editor)

This test creates a user, creates a 30-minute link with a fake hash (`repeat('a', 64)`), uses it, then tries to use it again. It cancels itself at the end, so nothing is saved, and the message at the bottom is the result. Run it exactly as one block:

```sql
do $$
declare
    v_uid    bigint;
    v_first  int;
    v_second int;
begin
    -- Test setup (only until S1-DBA-05 is merged)
    insert into role (role_code, role_name) values ('user', 'User') on conflict (role_code) do nothing;

    insert into app_user (email, first_name, last_name)
    values ('tokentest@example.com', 'Tok', 'Test') returning user_id into v_uid;

    insert into password_reset_token (user_id, token_hash, purpose, expires_at)
    values (v_uid, repeat('a', 64), 'reset', now() + interval '30 minutes');

    -- Use the link. One statement, so a link can only work once.
    update password_reset_token set is_used = true, used_at = now()
    where token_hash = repeat('a', 64) and purpose = 'reset'
      and not is_used and not is_deleted and expires_at > now();
    get diagnostics v_first = row_count;

    -- Use the same link again. It must be refused.
    update password_reset_token set is_used = true, used_at = now()
    where token_hash = repeat('a', 64) and purpose = 'reset'
      and not is_used and not is_deleted and expires_at > now();
    get diagnostics v_second = row_count;

    raise exception 'TEST RESULT (rolled back, nothing saved): first use changed % row(s), second use changed % row(s)', v_first, v_second;
end;
$$;
```

The editor shows this as an error. That is intended. **Expected message:** `first use changed 1 row(s), second use changed 0 row(s)`. The second `0` is the proof that a link works only once.

### 3. In your app code

Hash the token from the link, then use the same single statement:

```js
const hash = crypto.createHash('sha256').update(tokenFromLink).digest('hex');
const { rows } = await pool.query(
  `update password_reset_token
      set is_used = true, used_at = now()
    where token_hash = $1 and purpose = 'reset'
      and not is_used and not is_deleted and expires_at > now()
    returning user_id`,
  [hash]
);
if (rows.length === 0) { /* invalid, expired or already used */ }
```

### Common errors (S1-DBA-04)

| Error says | Cause |
|---|---|
| duplicate key ... `password_reset_token_hash_uq` | That token hash already exists. Tokens must be random. |
| violates foreign key ... `user_id` | The user does not exist. |
| violates check constraint `token_purpose_ck` | `purpose` must be exactly `reset` or `set_password`. |
| violates check constraint `token_expiry_ck` or `token_used_ck` | The expiry must be in the future, and a used token needs `used_at` set. |
| the database refuses a delete | Hard deletes are blocked on purpose. Mark the token used instead. |

### Rules (S1-DBA-04)

- Your code decides how long a link lasts. Agree on the times with the team (for example 30 minutes for a reset).
- No row returned means the link is invalid, expired or already used. Show the same generic message for all three.
- When you issue a new link, invalidate the user's older unused links.
- **Never log or print a token or its hash.** Audit logging (S1-DBA-06) must also keep `token_hash` out of the log.

## END OF ADDENDUM S1-DBA-04


---

## ADDENDUM S1-DBA-05: Seed data

**Task:** Seed data: one superadmin account per team member, modules (Customer, Product, Human Resources, Sales, Reports), the per-action rights catalogue (36 rights, guide 3.8), default roles. No passwords in the repo; the first password is set via a one-time set-password link.
**For:** the DB Admin (steps 1 to 5), and Developers (what is seeded, and how to check it).

### Before you start

`python db/migrate.py status` must show S1-DBA-03 and S1-DBA-04 as `applied`. This task adds:
- `20261102000200_seed_roles_modules_rights.sql`
- `20261102000300_seed_superadmin_accounts.sql`
- `db/issue_set_password_links.py` (a script, not a migration)

### What gets seeded

| Table | Rows | Details |
|---|---|---|
| `role` | 3 | `superadmin`, `admin`, `user` |
| `module` | 5 | `customer`, `product`, `hr`, `sales`, `reports` |
| `permission` | 36 | Customer 3, Product 6, Human Resources 13, Sales 7, Reports 7 |
| `app_user` | one per team member | role `superadmin`, status `active`, **no password** |

The rights use the same keys as the prototype's Rights dialog:

| Module | Right codes |
|---|---|
| `customer` | `customers.add`, `customers.edit`, `customers.delete` |
| `product` | `products.add`, `products.edit`, `products.delete`, `products.priceAdd`, `products.priceEdit`, `products.priceDelete` |
| `hr` | `hr.jobAdd`, `hr.jobEdit`, `hr.jobDelete`, `hr.deptAdd`, `hr.deptEdit`, `hr.deptDelete`, `hr.empAdd`, `hr.empEdit`, `hr.empDelete`, `hr.jhView`, `hr.jhAdd`, `hr.jhEdit`, `hr.jhDelete` |
| `sales` | `sales.add`, `sales.edit`, `sales.delete`, `sales.detailView`, `sales.detailAdd`, `sales.detailEdit`, `sales.detailDelete` |
| `reports` | `reports.topCustomers`, `reports.productMaster`, `reports.topProducts`, `reports.activeEmployees`, `reports.allEmployees`, `reports.empJobHistory`, `reports.topSales` |

### For the DB Admin

**1. Check the team list.** Open `20261102000300_seed_superadmin_accounts.sql`. It holds the team's names and emails (currently a provisional list of five). Correct any name or email, and add or remove rows to match the team, **before you merge**: a merged migration cannot be edited. If a `REPLACE_...` placeholder is ever left in a row, the file stops with an error and nothing is applied. Do **not** add passwords.

**2. Apply the migrations.**
```bash
python db/migrate.py
```

**3. Issue the one-time links.** Add these to your own `.env` (not the repo):
```
APP_BASE_URL=http://localhost:3000
SET_PASSWORD_PATH=/set-password
```
`SET_PASSWORD_PATH` must match the set-password page the Developers build in S1-DEV-03. Then:
```bash
python db/issue_set_password_links.py
```
It prints one link per superadmin. Options: `--email someone@example.com` for one account, `--days 3` to change the lifetime (default 7), `--role all` to include other roles.

**4. Send each link privately** to its owner (a private message, not the group chat, and never a file in the repo). The links are shown once and saved nowhere. Only the hashes are stored in the database.

**5. Members set their password** by opening their link once. If a link expires, is lost, or leaks, run the script again for that email. It cancels the older unused links and prints a new one.

### Check it worked (SQL Editor, read-only)

```sql
select count(*) from role;          -- 3
select count(*) from module;        -- 5
select count(*) from permission;    -- 36
select module_code, count(*) from permission group by module_code;   -- 3, 6, 13, 7, 7

select email, role_code, account_status, password_hash is null as no_password
from app_user_active where role_code = 'superadmin';                 -- one row per member, no_password = true

select u.email, t.purpose, t.expires_at, t.is_used
from password_reset_token t join app_user u on u.user_id = t.user_id
where t.purpose = 'set_password' order by t.token_id desc;           -- one unused row per member after step 3
```

### For Developers

- After this is merged, you no longer need the "test setup" block from the S1-DBA-03 addendum: roles, modules and rights exist.
- Registration (S1-DEV-02) now works, because the `user` role exists.
- Superadmin accounts exist but **cannot sign in until their owners use the one-time link**. S1-DEV-03 must provide the set-password page at the path set in `SET_PASSWORD_PATH`, and use the S1-DBA-04 token query to accept the link once.
- Superadmin powers come from the **role**, so there are no `user_permission` rows for superadmins. Check the role in code.

### Common errors (S1-DBA-05)

| Error says | Cause |
|---|---|
| `Fill in the real team list in this file first` | A `REPLACE_...` row is still in the superadmin file. Replace it, or delete the row. |
| violates foreign key ... `role` | The roles file did not run first, or S1-DBA-03 is not applied. Run `python db/migrate.py status`. |
| `No matching accounts without a password. Nothing to do.` | Everyone already has a password, or the email or role filter matches nobody. |
| The link opens a "not found" page | `SET_PASSWORD_PATH` in your `.env` does not match the Developers' page. |
| The link says invalid or expired | It was used, expired, or replaced by a newer one. Issue a new link. |

### Rules (S1-DBA-05)

- **No passwords, and no links or tokens, in the repo.** The superadmin file holds names and emails only.
- Because it holds the team's emails, keep the repository **private**.
- If a link leaks, issue a new one at once. This cancels the old one.
- Never change a seed file after it is merged. Fix a mistake with a new migration.

## END OF ADDENDUM S1-DBA-05


---

## ADDENDUM S1-DBA-06: Logged-in user in the audit trail

**Task:** Make `audit_user()` record the logged-in user in `audit_log`; test it.
**For:** the DB Admin (apply and test), and Developers (what every data-changing request must do).

### Before you start

- S1-DBA-02 is applied (it created `audit_log`, `audit_user()` and the stamps).
- `python db/migrate.py status` shows `20261103000100_audit_user_logged_in_name.sql` as `applied`.
- The full end-to-end test needs S1-DEV-03 (login), because only a real login knows who the user is.

### How it works

Everyone shares one database login, so the database cannot tell users apart by itself. The app tells it, at the start of each data-changing transaction:

```sql
select set_config('app.username', 'someone@example.com', true);
```

`audit_user()` uses that name for the **stamp** (`EDIT someone@example.com 2026-11-03 10:15 AM`) and for `audit_log.action_by`. If no name is set (seeds, migrations, SQL Editor work), it uses the database login instead.

### What the migration changes

| Change | Why |
|---|---|
| `audit_user()` cuts the name to 80 characters | A long name can never make a write fail |
| `audit_log.action_by`: 50 to 100 characters | An email no longer overflows the column |
| `stamp` on the 10 HOPE tables: 60 to 120 characters | Same reason. The `*_active` views are dropped and recreated around this change, because PostgreSQL will not change a column that a view uses. |

It does **not** attach audit logging to `app_user`, `user_permission` or `password_reset_token`. That is a separate task.

### For Developers: the required pattern

Every request that inserts, updates or soft-deletes must run in a transaction that sets the name first. Put it in one helper and use it everywhere:

```js
async function withUser(pool, username, work) {
  const client = await pool.connect();
  try {
    await client.query('begin');
    await client.query("select set_config('app.username', $1, true)", [username]);
    const result = await work(client);
    await client.query('commit');
    return result;
  } catch (e) {
    await client.query('rollback');
    throw e;
  } finally {
    client.release();
  }
}

// Example
await withUser(pool, req.session.user.email, (db) =>
  db.query('update customer set address = $1 where custno = $2', [address, custno])
);
```

Rules:
- **Use the signed-in user from the server session**, never a name sent by the browser.
- **Keep the final `true`** in `set_config`. It makes the name last only for this transaction. Never use a plain `SET`: connections are shared between users, so a session-wide name would be recorded against the next person's changes.
- Reads (`select`) do not need it.
- If you forget, nothing breaks: the change is recorded under the database login (something like `postgres.xxxx`), so the audit trail names the wrong actor.

### Test it (DB Admin)

**1. Automatic test.** It changes one customer inside a transaction, checks the results, and rolls everything back:
```bash
python db/test_audit_user.py
```
Expected: six `PASS` lines and `All checks passed.`

| Check | Proves |
|---|---|
| named user goes into `audit_log` / the stamp | The name is recorded |
| no name set: database login is used | The fallback works |
| 200-character name is cut to 80, write succeeds | Long names cannot break a write |
| name does not leak into the next transaction | The setting is transaction-local |
| test left no rows behind | Nothing was saved |

**2. Manual test in the SQL Editor** (cancels itself, so nothing is saved):
```sql
do $$
declare
    v_action text;
    v_by     text;
    v_stamp  text;
    v_cust   text;
begin
    perform set_config('app.username', 'jdoe@gmail.com', true);
    select custno into v_cust from customer where not is_deleted order by custno limit 1;
    update customer set payterm = case payterm when 'COD' then '30D' else 'COD' end where custno = v_cust;
    select action, action_by into v_action, v_by from audit_log order by audit_id desc limit 1;
    select stamp into v_stamp from customer where custno = v_cust;
    raise exception 'TEST RESULT (rolled back, nothing saved): action=%, action_by=%, stamp=%', v_action, v_by, v_stamp;
end;
$$;
```
Expected message: `action=EDIT, action_by=jdoe@gmail.com, stamp=EDIT jdoe@gmail.com ...`. The editor shows it as an error. That is intended.

**3. End-to-end test (after S1-DEV-03).** Sign in as a real user, change a customer on the screen, then run:
```sql
select audit_id, table_name, action, record_key, action_by, action_at
from audit_log order by audit_id desc limit 5;
```
`action_by` should be the signed-in user's email, not the database login.

### Common errors (S1-DBA-06)

| Error says | Cause |
|---|---|
| `cannot alter type of a column used by a view or rule` | Someone made another view that uses a `stamp` column. Drop that view, apply the migration, then recreate the view. |
| `value too long for type character varying(50)` or `(60)` | The migration is not applied yet |
| `action_by` shows `postgres.xxxx` instead of a user | The app did not run `set_config` in that transaction |
| `action_by` shows the wrong person | The name was set for the whole session (`SET`) instead of the transaction, or comes from the browser |
| test script: `No customer rows to test with` | The S1-DBA-02 sample data is not applied |

### Rules (S1-DBA-06)

- The name comes from the server's session, never from the browser.
- Anyone who can connect to the database can set any name, so `DATABASE_URL` stays secret and the tables stay closed to Supabase's public API.
- The audit trail is append-only. A wrong `action_by` cannot be corrected afterward, so get the helper right from the start.

## END OF ADDENDUM S1-DBA-06


---

## ADDENDUM S2-DBA-01: Customer and product views and indexes

**Task:** Customer and product active views, indexes.
**For:** the DB Admin (apply and check), and Developers building the customer and product lists (S2-DEV-01, S2-DEV-04).

### Before you start

- S1-DBA-02 and S1-DBA-06 are applied.
- `python db/migrate.py status` shows `20261104000100_customer_product_indexes.sql` as `applied`.

### The views (already there)

| View | Shows |
|---|---|
| `customer_active` | Customers where `is_deleted` is false |
| `product_active` | Products where `is_deleted` is false |

They were created in S1-DBA-02, so this task does not change them. Developers can use them now.

- **User role:** read from the `*_active` view, and do not send `is_deleted` or `stamp` to the screen (guide 3.3).
- **Admin and Superadmin:** read from the base table (`customer`, `product`) so deleted rows appear, with the Active / Inactive / All tabs.

### The indexes (new)

| Index | Table and column | Used for |
|---|---|---|
| `customer_custno_trgm_ix` | `customer.custno` | Search box |
| `customer_custname_trgm_ix` | `customer.custname` | Search box |
| `customer_address_trgm_ix` | `customer.address` | Search box |
| `product_prodcode_trgm_ix` | `product.prodcode` | Search box |
| `product_description_trgm_ix` | `product.description` | Search box |
| `pricehist_prodcode_effdate_ix` | `pricehist (prodcode, effdate DESC)` | Current price of a product |

Why every searched column has an index: the search is an `OR` across columns, and PostgreSQL can only use the indexes if **every** column in the `OR` has one. If a Developer wants the search to cover another column (for example `payterm` or `unit`), tell the DB Admin so an index is added.

### For Developers: the search query

Escape what the user types, so a typed `%` or `_` is not treated as a wildcard:

```js
const escapeLike = (s) => s.replace(/[\\%_]/g, '\\$&');
const term = `%${escapeLike(search.trim())}%`;

const { rows } = await pool.query(
  `select custno, custname, address, payterm
     from customer_active
    where custno ilike $1 or custname ilike $1 or address ilike $1
    order by custno`,
  [term]
);
```

Products work the same way, on `prodcode` and `description`. Do not add other columns to the `OR` without asking.

### Check it worked (DB Admin)

```sql
-- 1. The six indexes exist
select tablename, indexname from pg_indexes
where schemaname = 'public' and indexname like '%\_ix' order by tablename, indexname;     -- 6 rows

-- 2. The views exist
select table_name from information_schema.views
where table_schema = 'public' and table_name in ('customer_active', 'product_active');    -- 2 rows
```

**3. Prove the search can use the index.** With only a few dozen rows, PostgreSQL normally prefers a plain scan, because it is faster at that size. This block forces it to consider the index and shows the plan. It cancels itself, so nothing is saved:

```sql
do $$
declare
    r    text;
    plan text := '';
begin
    set local enable_seqscan = off;
    for r in execute 'explain select custno, custname from customer_active where custno ilike ''%glob%'' or custname ilike ''%glob%'' or address ilike ''%glob%''' loop
        plan := plan || E'\n' || r;
    end loop;
    raise exception E'PLAN (rolled back, nothing saved):%', plan;
end;
$$;
```

Expected: the plan mentions `Bitmap Index Scan` on `customer_custname_trgm_ix` (and the other two customer indexes). The editor shows it as an error. That is intended. Change `customer_active` and the columns to try the product search.

### Honest note about size

The sample data is small (82 customers, 57 products), so these indexes will not make anything noticeably faster yet, and PostgreSQL will usually ignore them. They are there so the lists stay fast as the data grows. S2-DBA-06 (search performance check and index tuning) measures the real effect.

### Common errors (S2-DBA-01)

| Error says | Cause |
|---|---|
| `permission denied to create extension "pg_trgm"` | The connection is not the project owner. Use the DB Admin's `DATABASE_URL`, or enable `pg_trgm` in Database → Extensions. |
| `operator class "gin_trgm_ops" does not exist` | The extension did not install into the `extensions` schema. Check Database → Extensions. |
| The plan shows `Seq Scan` with the block above | The search has a column in the `OR` that has no index, or the table is empty |
| The list is slow for a long search word | Report it to the DB Admin with the exact query |

### Rules (S2-DBA-01)

- Do not add indexes by hand in the dashboard. Ask the DB Admin, who adds them with a migration.
- Never edit a migration after it is merged. Fix a mistake with a new one.

## END OF ADDENDUM S2-DBA-01


---

## ADDENDUM S2-DBA-02: Current price as of a given date

**Task:** Query: current price as of a given date.
**For:** the DB Admin (apply and check), and Developers building the product list, the product page and the sales screens.

### Before you start

- S2-DBA-01 is applied (it adds the index this query uses).
- `python db/migrate.py status` shows `20261104000200_price_as_of.sql` as `applied`.

### What it adds

| Object | What it does |
|---|---|
| `price_as_of(prodcode, date)` | The price that applies to one product on one date |
| `product_current_price` (view) | Active products with their price today, for the User role's product list |

### The rule

The price on a date is the **newest price whose effective date is on or before that date**.

| Situation | Result |
|---|---|
| A price starts exactly on the date | That price (the date is included) |
| A later price exists | Ignored until its date arrives |
| The newest price row was soft-deleted | Ignored, so the one before it applies |
| The date is before the product's first price | `NULL`. Show a dash, like P-004 in the guide (3.4). |
| The product does not exist | `NULL` |
| No date given | Today in the Philippines (Asia/Manila time) |

A price lives only as long as no newer one replaces it, so old sales keep the price they were sold at (guide 2.5).

### For Developers: how to use it

```sql
-- Product page "Current Price" (S2-DEV-08)
select price_as_of('PF0006');

-- Price on any date
select price_as_of('PF0006', '2010-06-01');

-- Product list for the User role (active products, price today)
select prodcode, description, unit, unitprice
from product_current_price
where description ilike $1 or prodcode ilike $1
order by prodcode;

-- Product list for Admins (all rows, including deleted)
select p.prodcode, p.description, p.unit, price_as_of(p.prodcode) as unitprice, p.is_deleted, p.stamp
from product p
order by p.prodcode;

-- Price of each sale line at its sale date (sale details, S2-DEV-12)
select d.prodcode, d.quantity,
       price_as_of(d.prodcode, s.salesdate) as unitprice,
       d.quantity * price_as_of(d.prodcode, s.salesdate) as line_total
from salesdetail d
join sales s on s.transno = d.transno
where s.transno = $1 and not d.is_deleted;
```

Rules:
- For sale lines, **always pass the sale date**. Never use today's price for an old sale.
- Show `NULL` as a dash on screen.
- Do not calculate prices in the app. Call the function, so every screen and report agrees.

### Check it worked (DB Admin)

**1. The totals match.** Both numbers come from the sample data:

```sql
select round(sum(d.quantity * price_as_of(d.prodcode, s.salesdate)), 2) as total
from salesdetail d join sales s on s.transno = d.transno
where s.transno = 'TR000001' and not d.is_deleted and not s.is_deleted;     -- 3284.70

select round(sum(d.quantity * price_as_of(d.prodcode, s.salesdate)), 2) as total
from salesdetail d join sales s on s.transno = d.transno
where not d.is_deleted and not s.is_deleted;                                -- 688935.47
```

**2. Every sale line has a price on its sale date** (expected: 0 rows):

```sql
select d.transno, d.prodcode, s.salesdate
from salesdetail d join sales s on s.transno = d.transno
where price_as_of(d.prodcode, s.salesdate) is null;
```

**3. Edge-case test.** It makes a throwaway product with three prices, tries the rules, and cancels itself, so nothing is saved. Run it as one block:

```sql
do $$
declare
    v_before  numeric;
    v_on_first numeric;
    v_between numeric;
    v_after   numeric;
    v_deleted numeric;
    v_future  numeric;
    v_on_last numeric;
    v_unknown numeric;
begin
    insert into product (prodcode, description, unit) values ('ZTEST1', 'Price test', 'pc');
    insert into pricehist (effdate, prodcode, unitprice) values
        ('2026-01-01', 'ZTEST1', 10.00),
        ('2026-06-01', 'ZTEST1', 12.50),
        ('2026-12-01', 'ZTEST1', 15.00);

    v_before   := price_as_of('ZTEST1', '2025-12-31');     -- NULL
    v_on_first := price_as_of('ZTEST1', '2026-01-01');     -- 10.00
    v_between  := price_as_of('ZTEST1', '2026-03-01');     -- 10.00
    v_after    := price_as_of('ZTEST1', '2026-07-01');     -- 12.50
    v_future   := price_as_of('ZTEST1', '2026-11-30');     -- 12.50
    v_on_last  := price_as_of('ZTEST1', '2026-12-01');     -- 15.00

    update pricehist set is_deleted = true where prodcode = 'ZTEST1' and effdate = '2026-06-01';
    v_deleted  := price_as_of('ZTEST1', '2026-07-01');     -- 10.00
    v_unknown  := price_as_of('NOPE', '2026-07-01');       -- NULL

    raise exception E'TEST RESULT (rolled back, nothing saved):\nbefore first=% | on first=% | between=% | after second=% | day before last=% | on last=% | second deleted=% | unknown product=%',
        v_before, v_on_first, v_between, v_after, v_future, v_on_last, v_deleted, v_unknown;
end;
$$;
```

**Expected message:** `before first=<NULL> | on first=10.00 | between=10.00 | after second=12.50 | day before last=12.50 | on last=15.00 | second deleted=10.00 | unknown product=<NULL>`. The editor shows it as an error. That is intended.

### Good to know

- **Deleting a price keeps its date slot.** `pricehist` is unique on date plus product, and a soft-deleted price still occupies its date. To add a price for a date whose price was deleted, **restore or edit** the old row instead of inserting a new one, or the insert fails with a duplicate key. The price history screens (S2-DEV-07) must handle this.
- **Time zone.** The database clock runs on UTC, so "today" is calculated in Philippine time inside the function. A price starting today shows from midnight Manila time.
- **The `product_current_price` view has no deleted products.** Admins use the product table directly.

### Common errors (S2-DBA-02)

| Error says | Cause |
|---|---|
| `function price_as_of(...) does not exist` | The migration is not applied, or the call passes the wrong types. Pass a text code and a date. |
| `permission denied for function price_as_of` | The call came through Supabase's public API. Use the server's `DATABASE_URL` connection. |
| A product shows no price | It has no price on or before that date, or its newer rows were soft-deleted |
| Test block: `duplicate key value` on `ZTEST1` | An earlier test row was committed by mistake. Soft-delete it and use a different code. |

### Rules (S2-DBA-02)

- Never edit a migration after it is merged. Fix a mistake with a new one.
- Price logic lives in the database. Do not rewrite it in app code.

## END OF ADDENDUM S2-DBA-02


---

## ADDENDUM S2-DBA-03: Validation constraints (payterm, unit)

**Task:** Validation constraints (payTerms, unit).
**For:** the DB Admin (apply and test), and Developers building the customer and product forms (S2-DEV-02, S2-DEV-05).

### Before you start

- S1-DBA-02 is applied.
- `python db/migrate.py status` shows `20261105000100_require_payterm_and_unit.sql` as `applied`.

### The rules

| Column | Allowed values | Required? | Enforced by |
|---|---|---|---|
| `customer.payterm` | `COD`, `30D`, `45D` | Yes (this task) | `pay_ck` (value rule, from S1-DBA-02) and `NOT NULL` (this task) |
| `product.unit` | `pc`, `ea`, `mtr`, `pkg`, `ltr` | Yes (this task) | `unit_ck` (value rule, from S1-DBA-02) and `NOT NULL` (this task) |

What this task changes: both columns were allowed to be empty, because a CHECK lets an empty value through. They are now required.

The values are **exact**. Capitals matter (`cod` is refused, and so is `pcs`), spaces are not trimmed, and the columns hold at most 3 characters.

### For Developers: the forms

Use drop-downs with exactly these values, so users cannot type something else. The labels shown on screen are yours to choose, for example:

| Stored value | Label on screen |
|---|---|
| `COD` | Cash on delivery |
| `30D` | Net 30 |
| `45D` | Net 45 |
| `pc` | Piece |
| `ea` | Each |
| `mtr` | Meter |
| `pkg` | Package |
| `ltr` | Liter |

The guide's screenshots and the prototype also show terms and units that the database does **not** allow (`Net 15`, `Prepaid`, `pcs`, `can`, `pair`). Follow the database list above, not the prototype's.

Clean the value in the server before saving:

```js
const payterm = String(body.payterm || '').trim().toUpperCase();   // COD, 30D, 45D
const unit    = String(body.unit    || '').trim().toLowerCase();   // pc, ea, mtr, pkg, ltr
```

Check in the app first and show a friendly message. The database is the safety net. If a bad value still reaches it, the error looks like this:

```js
try {
  await db.query('insert into customer (custno, custname, address, payterm) values ($1, $2, $3, $4)', [...]);
} catch (e) {
  if (e.code === '23514' && e.constraint === 'pay_ck')  return fieldError('payterm', 'Choose COD, 30D or 45D.');
  if (e.code === '23514' && e.constraint === 'unit_ck') return fieldError('unit', 'Choose a valid unit.');
  if (e.code === '23502') return fieldError(e.column, 'This field is required.');
  if (e.code === '22001') return fieldError(null, 'A value is too long.');
  throw e;
}
```

| Error code | Meaning |
|---|---|
| `23514` | The value is not in the allowed list. `e.constraint` names the rule (`pay_ck` or `unit_ck`). |
| `23502` | The value is missing. `e.column` names the column. |
| `22001` | The value is longer than the column allows (3 characters) |

### Check it worked (DB Admin)

**1. The rules and the required settings.**

```sql
select conrelid::regclass as table_name, conname, pg_get_constraintdef(oid) as rule
from pg_constraint where conname in ('pay_ck', 'unit_ck');            -- 2 rows

select table_name, column_name, is_nullable
from information_schema.columns
where table_schema = 'public'
  and ((table_name = 'customer' and column_name = 'payterm')
    or (table_name = 'product'  and column_name = 'unit'));           -- is_nullable = NO for both
```

**2. Try good and bad values.** This block tries each value on a throwaway row and cancels itself, so nothing is saved. Run it as one block:

```sql
do $$
declare
    cand   text;
    result text := '';
    n      int  := 0;
begin
    foreach cand in array array['COD', '30D', '45D', 'cod', '60D', 'Net 30', ' COD', '', null]
    loop
        n := n + 1;
        begin
            insert into customer (custno, custname, address, payterm) values ('Z' || n, 'Test', 'Test', cand);
            result := result || E'\ncustomer payterm ' || quote_nullable(cand) || ' -> accepted';
        exception
            when check_violation then
                result := result || E'\ncustomer payterm ' || quote_nullable(cand) || ' -> REFUSED (not an allowed value)';
            when not_null_violation then
                result := result || E'\ncustomer payterm ' || quote_nullable(cand) || ' -> REFUSED (required)';
            when string_data_right_truncation then
                result := result || E'\ncustomer payterm ' || quote_nullable(cand) || ' -> REFUSED (too long)';
        end;
    end loop;

    n := 0;
    foreach cand in array array['pc', 'ea', 'mtr', 'pkg', 'ltr', 'PC', 'pcs', 'can', 'pair', '', null]
    loop
        n := n + 1;
        begin
            insert into product (prodcode, description, unit) values ('ZT' || n, 'Test', cand);
            result := result || E'\nproduct unit ' || quote_nullable(cand) || ' -> accepted';
        exception
            when check_violation then
                result := result || E'\nproduct unit ' || quote_nullable(cand) || ' -> REFUSED (not an allowed value)';
            when not_null_violation then
                result := result || E'\nproduct unit ' || quote_nullable(cand) || ' -> REFUSED (required)';
            when string_data_right_truncation then
                result := result || E'\nproduct unit ' || quote_nullable(cand) || ' -> REFUSED (too long)';
        end;
    end loop;

    raise exception E'TEST RESULT (rolled back, nothing saved):%', result;
end;
$$;
```

**Expected:** `COD`, `30D`, `45D`, `pc`, `ea`, `mtr`, `pkg` and `ltr` are accepted. `cod`, `60D`, the empty value, `PC`, `pcs` and `can` are refused as not allowed. `Net 30`, ` COD` and `pair` are refused as too long. `NULL` is refused as required. The editor shows the message as an error. That is intended. If the NULL lines say `accepted`, the migration is not applied yet.

### Good to know

- **Adding a new term or unit later** (say `60D`) needs a new migration that drops and recreates `pay_ck` or `unit_ck` with the longer list. Tell the DB Admin first, and update the drop-down at the same time.
- **Longer codes need a wider column.** `payterm` and `unit` hold 3 characters, so a code like `NET30` needs the column widened in the same migration.
- **The lists are written in two places** (the database rule and the form's drop-down). They must be changed together. If the team wants a single source, the DB Admin can move the lists into small lookup tables that the forms read.
- **Other fields are not covered by this task.** `custname`, `address` and `description` can still be empty. Ask for a separate task if the team wants them required.

### Common errors (S2-DBA-03)

| Error says | Cause |
|---|---|
| `column "payterm" of relation "customer" contains null values` (or `unit` of `product`) | A row has no value. Fix that row, then apply the migration again. |
| violates check constraint `pay_ck` or `unit_ck` | The value is not in the allowed list. Check capitals and spaces. |
| `null value in column "payterm"` or `"unit"` violates not-null constraint | The form sent no value. Make the field required in the form. |
| `value too long for type character varying(3)` | The value has more than 3 characters |

### Rules (S2-DBA-03)

- Never edit a migration after it is merged. Fix a mistake with a new one.
- Keep the form's drop-down lists and the database rules identical.

## END OF ADDENDUM S2-DBA-03


---

## ADDENDUM S2-DBA-04: Child-record delete checks for customer and product

**Task:** Verify child-record delete checks for customer and product.
**For:** the DB Admin (apply and test), and Developers building customer and product soft delete (S2-DEV-03, S2-DEV-06).

### Before you start

- S1-DBA-02 and S2-DBA-01 are applied.
- `python db/migrate.py status` shows `20261105000200_child_delete_check_errors.sql` as `applied`.

### The rules (already in the database)

A row is "deleted" by setting `is_deleted = true`. The database refuses that while the row still has **active** (not deleted) child rows:

| Parent | Refused while it has active | Allowed when |
|---|---|---|
| `customer` | sales | it has no sales, or all of them are deleted |
| `product` | sale lines **or** prices | it has no sale lines and no prices, or all of them are deleted |

Restoring is never blocked. Hard deletes (`DELETE`) are always refused.

### What this task changes

| Change | Why |
|---|---|
| The refusal now has error code `23503` and the constraint name `has_active_children` | Before, it was a plain `P0001` error, so the app could only recognise it by reading the message text |
| `DETAIL` says what is blocking, e.g. `3 active sale(s) still exist for this customer.` or `26 active sale line(s) and 2 active price(s) still exist for this product.` | The screen can show a useful reason |
| Indexes `sales_custno_ix` and `salesdetail_prodcode_ix` | The checks look up sales by customer and sale lines by product |

The message text itself is unchanged: `Cannot delete customer row: 3 active related record(s) still exist.`

### For Developers: showing the refusal

```js
try {
  await withUser(pool, req.session.user.email, (db) =>
    db.query('update customer set is_deleted = true where custno = $1', [custno])
  );
} catch (e) {
  if (e.code === '23503' && e.constraint === 'has_active_children') {
    return res.status(409).json({ ok: false, message: 'This customer cannot be deleted yet.', detail: e.detail });
  }
  throw e;
}
```

- Test **both** `e.code` and `e.constraint`. `23503` is also used for ordinary foreign key errors, for example a sale for a customer that does not exist.
- Show `e.detail` on screen so the user knows what to remove first.
- Use `409 Conflict` for this response, not `500`.

### Testing deletes: the sample data is almost all protected

| | Count | Deletable right now |
|---|---|---|
| Customers | 82 | **1** (the other 81 have sales) |
| Products | 57 | **0** (56 have sale lines, and all 57 have prices) |

To test a successful delete, **create a new customer or product** in the screen and delete that one. For a product, delete its prices first (or create it without one).

### Check it worked (DB Admin)

**1. The indexes exist** (expected: 2 rows).

```sql
select indexname from pg_indexes
where schemaname = 'public' and indexname in ('sales_custno_ix', 'salesdetail_prodcode_ix');
```

**2. Try every case.** This block creates throwaway rows, tries each case, and cancels itself, so nothing is saved. Run it as one block:

```sql
do $$
declare
    result text := '';
    v_cust  text;
    v_prod  text;
    v_emp   text;
begin
    select custno   into v_cust from sales       where not is_deleted limit 1;
    select prodcode into v_prod from salesdetail where not is_deleted limit 1;
    select empno    into v_emp  from employee    where not is_deleted limit 1;

    -- 1. a customer that has active sales
    begin
        update customer set is_deleted = true where custno = v_cust;
        result := result || E'\n1  customer with sales: DELETED (wrong)';
    exception when others then
        result := result || E'\n1  customer with sales: refused [' || SQLSTATE || '] ' || SQLERRM;
    end;

    -- 2. a customer with no sales: deleted, then restored
    insert into customer (custno, custname, address, payterm) values ('ZC001', 'Test', 'Test', 'COD');
    begin
        update customer set is_deleted = true  where custno = 'ZC001';
        update customer set is_deleted = false where custno = 'ZC001';
        result := result || E'\n2  customer with no sales: deleted and restored (ok)';
    exception when others then
        result := result || E'\n2  customer with no sales: refused (wrong) [' || SQLSTATE || '] ' || SQLERRM;
    end;

    -- 3. a customer whose only sale is deleted
    insert into customer (custno, custname, address, payterm) values ('ZC002', 'Test', 'Test', 'COD');
    insert into sales (transno, salesdate, custno, empno) values ('ZS000001', current_date, 'ZC002', v_emp);
    begin
        update customer set is_deleted = true where custno = 'ZC002';
        result := result || E'\n3a customer with an active sale: DELETED (wrong)';
    exception when others then
        result := result || E'\n3a customer with an active sale: refused [' || SQLSTATE || ']';
    end;
    update sales set is_deleted = true where transno = 'ZS000001';
    begin
        update customer set is_deleted = true where custno = 'ZC002';
        result := result || E'\n3b same customer after its sale is deleted: deleted (ok)';
    exception when others then
        result := result || E'\n3b same customer after its sale is deleted: refused (wrong) [' || SQLSTATE || '] ' || SQLERRM;
    end;

    -- 4. a product that has active sale lines
    begin
        update product set is_deleted = true where prodcode = v_prod;
        result := result || E'\n4  product with sale lines: DELETED (wrong)';
    exception when others then
        result := result || E'\n4  product with sale lines: refused [' || SQLSTATE || '] ' || SQLERRM;
    end;

    -- 5. a product with a price only: refused, then allowed once the price is deleted
    insert into product (prodcode, description, unit) values ('ZP0001', 'Test', 'pc');
    insert into pricehist (effdate, prodcode, unitprice) values ('2026-01-01', 'ZP0001', 1.00);
    begin
        update product set is_deleted = true where prodcode = 'ZP0001';
        result := result || E'\n5a product with an active price: DELETED (wrong)';
    exception when others then
        result := result || E'\n5a product with an active price: refused [' || SQLSTATE || ']';
    end;
    update pricehist set is_deleted = true where prodcode = 'ZP0001';
    begin
        update product set is_deleted = true where prodcode = 'ZP0001';
        result := result || E'\n5b same product after its price is deleted: deleted (ok)';
    exception when others then
        result := result || E'\n5b same product after its price is deleted: refused (wrong) [' || SQLSTATE || '] ' || SQLERRM;
    end;

    -- 6. a product with nothing attached
    insert into product (prodcode, description, unit) values ('ZP0002', 'Test', 'pc');
    begin
        update product set is_deleted = true where prodcode = 'ZP0002';
        result := result || E'\n6  product with nothing attached: deleted (ok)';
    exception when others then
        result := result || E'\n6  product with nothing attached: refused (wrong) [' || SQLSTATE || '] ' || SQLERRM;
    end;

    -- 7. a real DELETE is always refused
    begin
        delete from customer where custno = 'ZC001';
        result := result || E'\n7  hard delete: ALLOWED (wrong)';
    exception when others then
        result := result || E'\n7  hard delete: refused [' || SQLSTATE || ']';
    end;

    -- 8. known gap: a new sale line for an already-deleted product
    insert into sales (transno, salesdate, custno, empno) values ('ZS000002', current_date, v_cust, v_emp);
    begin
        insert into salesdetail (transno, prodcode, quantity) values ('ZS000002', 'ZP0002', 1);
        result := result || E'\n8  new sale line for a deleted product: accepted (known gap)';
    exception when others then
        result := result || E'\n8  new sale line for a deleted product: refused [' || SQLSTATE || ']';
    end;

    raise exception E'TEST RESULT (rolled back, nothing saved):%', result;
end;
$$;
```

**Expected** (the editor shows it as an error, which is intended):

| Line | Expected |
|---|---|
| 1 | refused `[23503]`, with the message `Cannot delete customer row: N active related record(s) still exist.` |
| 2 | deleted and restored (ok) |
| 3a | refused `[23503]` |
| 3b | deleted (ok) |
| 4 | refused `[23503]` |
| 5a | refused `[23503]` |
| 5b | deleted (ok) |
| 6 | deleted (ok) |
| 7 | refused (the code is `P0001`) |
| 8 | accepted (known gap) |

If the refusals show `[P0001]` instead of `[23503]`, the migration is not applied yet. The rules still work, but without the clean error code.

### Findings from the check

1. **Every product with a price is protected.** All 57 sample products have prices, and prices count as active children. To delete a product, its prices must be deleted first, and it must have no active sale lines. The S2-DEV-06 screen should say this in plain words (use `e.detail`), or the team can decide that deleting a product also deletes its prices.
2. **Children can still be added under a deleted parent (line 8).** The rule only guards the moment a parent is deleted. A new sale line for a deleted product, or a new sale for a deleted customer, is accepted by the database. The Sales forms (Sprint 3) should offer only active customers and products (`customer_active`, `product_active`). A database rule for this can be added as a separate task if the team wants it.
3. **Restore is not checked** against the parent. Restoring a sale line whose product is deleted works. This is the same gap as finding 2.

### Common errors (S2-DBA-04)

| Error says | Cause |
|---|---|
| `Cannot delete customer row: N active related record(s) still exist.` | The rule working as intended. Delete or move the related rows first. |
| `Cannot delete product row: ...` | The product still has active sale lines or prices |
| `Hard delete/truncate not allowed on customer. Use UPDATE ... SET is_deleted = true.` (code `P0001`) | A real `DELETE` was tried. Set `is_deleted = true` instead. |
| The test block's line 1 says `DELETED (wrong)` | The customer picked has no active sales. Not a failure of the rule. Use a customer that has sales. |

### Rules (S2-DBA-04)

- Never edit a migration after it is merged. Fix a mistake with a new one.
- The app must show the reason. A silent failure on the Delete button looks like a bug.

## END OF ADDENDUM S2-DBA-04


---

## ADDENDUM S2-DBA-05: Demo data for customer, product, price history

**Task:** Demo data for customer, product, price history.
**For:** the DB Admin (apply and check). Testers use `SPRINT2_TEST_DATA_ASSUMPTIONS.md`.

### Before you start

- S2-DBA-03 and S2-DBA-04 are applied.
- `python db/migrate.py status` shows `20261106000100_demo_data_customer_product_price.sql` as `applied`.

### What it adds

The sample data stays as the base. This file adds only the cases the sample data cannot show:

| Case | Added |
|---|---|
| Deleted customer and product (Restore, Inactive tab) | `D0004`, `DM0004` |
| Customers and products that can be deleted | `D0001` to `D0003`, `D0005` to `D0008`, `DM0006`, `DM0008` |
| A product with no price (dash) | `DM0004`, `DM0006` |
| A future-dated price | `DM0001` (14.50 from 2027-01-01) |
| A product with several prices, one deleted | `DM0007` |
| Units `ltr`, `pkg`, `mtr` | `DM0003`, `DM0004` and `DM0008`, `DM0005` |
| `%` and `_` in a name (search escaping) | `D0006`, `D0007` |
| Longest allowed values | `D0008` (name 20, address 50), `DM0008` (description 30) |

Codes start with `D` and `DM` so they are easy to tell apart from the sample data. All names are fictional. No sales are added.

### Check it worked (right after applying)

```sql
select 'customers' as what, count(*) filter (where not is_deleted) as active,
       count(*) filter (where is_deleted) as inactive, count(*) as total from customer
union all
select 'products', count(*) filter (where not is_deleted), count(*) filter (where is_deleted), count(*) from product
union all
select 'price rows', count(*) filter (where not is_deleted), count(*) filter (where is_deleted), count(*) from pricehist;
```

Expected: customers **89 / 1 / 90**, products **64 / 1 / 65**, price rows **89 / 1 / 90**. These numbers only hold until someone changes the data.

```sql
select price_as_of('DM0001', '2026-11-05') as widget_now,        -- 13.75
       price_as_of('DM0001', '2027-01-01') as widget_2027,       -- 14.50
       price_as_of('DM0007', '2026-11-05') as test_item,         -- 12.00 (the deleted 99.00 is ignored)
       price_as_of('DM0006', '2026-11-05') as no_price;          -- NULL
```

### Good to know

- **Rows cannot be hard-deleted**, so these rows stay. Keep the demo set small, and add more only through a new migration.
- **The future price goes stale.** After 2027-01-01, `DM0001`'s current price becomes 14.50, and the Testers' expected values change.
- **The guide's names and values were adjusted** to what the database allows: Prepaid became `COD`, Net 15 became `30D`, "can" became `ltr`, "pair" became `pkg`, "pcs" became `pc`, "meter" became `mtr`.
- **The stamp reads `system`** (like the sample data), because the file sets the audit name for its own transaction.

### Common errors (S2-DBA-05)

| Error says | Cause |
|---|---|
| violates check constraint `pay_ck` or `unit_ck` | A value outside the allowed list |
| `null value in column "payterm"` (or `unit`) | A row has no value (S2-DBA-03 makes them required) |
| The counts differ from the table above | Someone changed the data after the file was applied |

### Rules (S2-DBA-05)

- Never edit a migration after it is merged. Fix a mistake with a new one.
- Never put real people or real company data in demo data.

## END OF ADDENDUM S2-DBA-05


---

## ADDENDUM S2-DBA-06: Search performance check and index tuning

**Task:** Search performance check and index tuning.
**For:** the DB Admin (run the check and decide), and Developers building the customer and product lists (S2-DEV-01, S2-DEV-04).

### Before you start

- S2-DBA-01 and S2-DBA-02 are applied (the indexes this check measures).
- Your `.env` has `DATABASE_URL`, and the virtual environment is active.

### Why a special check is needed

The real tables hold a few dozen rows, which is too few for PostgreSQL to use an index. It reads the whole table, because that is faster at that size. So an `explain` on the real tables proves nothing. The check below tests the **same indexes on a realistic amount of generated data** instead.

### Run it

```bash
python db/test_search_performance.py
```

Use `--rows 20000` if your connection times out (the default is 50000 customers, 25000 products and 75000 prices).

What it does:
1. Makes **temporary copies** of `customer`, `product`, `pricehist` (and, since S3-DBA-06, `employee` and `jobhistory`), with the same columns and the **same indexes copied from the real tables**.
2. Fills them with generated rows and analyzes them.
3. Times the search queries twice: once as PostgreSQL normally plans them, and once with index scans forbidden.
4. **Rolls everything back.** Nothing is saved, and the real tables are never touched.

### Reading the result

```
test                                              indexes   no index   faster   index used?
customer search, rare text '...'                    0.8ms     40.0ms      50x   yes
...
PASS  A rare customer search can use an index
PASS  The price lookup for a product list can use the price index
INFO  A 1-character search did NOT use an index (trigram indexes need at least 3 characters).
```

The numbers above are only an example of the layout. Timings depend on your Supabase plan, so compare the **"indexes" and "no index" columns with each other**, not with another machine.

| Row | Healthy result |
|---|---|
| Customer or product search, rare text | `yes`, much faster than "no index" (or `if forced`, see below) |
| Search with no match (`zzz`) | `yes`. It is the biggest win: PostgreSQL rules out every row without reading them. |
| Search with 3 characters | `yes` |
| Search with 1 character | **`no`, and that is expected.** A trigram index needs at least 3 characters. |
| Product list: price for 50 products | `yes` (`pricehist_prodcode_effdate_ix`) |

The script exits with code 0 when all the PASS checks pass (two for customers and products, and since S3-DBA-06 two more for employees), and 1 when one fails.

**A check passes when an index can serve the query.** In the last column, `yes` means PostgreSQL chose the index on its own. `if forced` means it chose a plain scan on its own, which is normal when a table is small enough that reading it all is cheap, but it did use the index when plain scans were switched off. So the index works. `no` means no index could serve the query, and that is a real problem.

### What to do with the result

| You see | It means | Do this |
|---|---|---|
| FAIL: no index can serve the rare search | An index is missing, or the query searches a column that has none | Run check 1 of the S2-DBA-01 addendum. Ask the Developers for the exact search SQL and compare its columns with the indexed ones. |
| FAIL: no index can serve the price lookup | `pricehist_prodcode_effdate_ix` is missing, or the query changed shape | Confirm the index exists, and make sure the Developers call `price_as_of()` |
| 1-character search is slow | Expected | Ask the Developers to require **at least 3 characters** before searching |
| Everything is fast even with "no index" | The generated data is too small for your server | Run with a larger `--rows` |

### Advice for Developers

- **Require at least 3 characters** before running the search, and say so in the box ("Type at least 3 characters").
- **Wait for a pause in typing** (about 300 milliseconds) before sending a search, so each keystroke does not run a query.
- **Page the results** (for example 50 at a time) instead of loading every row.
- **Search only the indexed columns:** customer number, name, address; product code, description. Do not wrap a column in a function (such as `lower(custname)`), because that defeats the index. `ilike` already ignores capitals.
- Escape `%` and `_` in what the user types (see the S2-DBA-01 addendum).

### Keep an eye on the real indexes (DB Admin)

After the screens have been used for a while, check which indexes are actually used, and how big they are:

```sql
select s.relname as table_name, s.indexrelname as index_name, s.idx_scan as times_used,
       pg_size_pretty(pg_relation_size(s.indexrelid)) as size
from pg_stat_user_indexes s
where s.schemaname = 'public'
  and s.indexrelname in ('customer_custno_trgm_ix', 'customer_custname_trgm_ix', 'customer_address_trgm_ix',
                         'product_prodcode_trgm_ix', 'product_description_trgm_ix',
                         'pricehist_prodcode_effdate_ix', 'sales_custno_ix', 'salesdetail_prodcode_ix')
order by s.relname, s.indexrelname;
```

- **`times_used` is 0 after weeks of real use:** the index is not helping. It can be dropped with a new migration, which also saves work on every insert and update.
- **Trigram indexes are large and add cost to every write.** They are worth it only on columns people really search. If the team does not search by customer number or product code, drop those two.
- While the data is small, `times_used` stays low even for useful indexes, so judge by the performance check above, not by this query alone.

### Good to know

- The check uses **random generated text**, not your real names. Real data is less evenly spread, so treat the results as a guide to whether an index is used, not as exact timings.
- Run it again **once the Developers' screens exist**, and compare the queries they really run with the ones in the script.
- After a large bulk load into the real tables, run `analyze customer;` (and the same for the other tables) so PostgreSQL knows the new sizes.

### Common errors (S2-DBA-06)

| Error says | Cause |
|---|---|
| `DATABASE_URL is missing` | `.env` does not exist, or the file is not in the repo's top folder |
| `relation "customer" does not exist` | The base migrations are not applied. Run `python db/migrate.py`. |
| `canceling statement due to statement timeout` | Too many rows for your connection. Run with `--rows 20000`. |
| `permission denied to create temporary tables` | The connection is not the project owner. Use the DB Admin's `DATABASE_URL`. |
| FAIL lines even with the S2-DBA-01 indexes applied | See the table above. The indexes may be missing from the real tables. |

### Rules (S2-DBA-06)

- Never add or drop an index by hand in the dashboard. Use a migration.
- Never edit a migration after it is merged. Fix a mistake with a new one.
- Put the result table in the PR description, so the decision is on record.

## END OF ADDENDUM S2-DBA-06


---

## ADDENDUM S3-DBA-01: Employee current job and department

**Task:** Views/queries: employee current job and department.
**For:** the DB Admin (apply and check), and Developers building the HR screens (S3-DEV-03, S3-DEV-04, S3-DEV-07).

### Before you start

- The base tables from S1-DBA-02 and the audit/soft-delete columns are applied.
- `python db/migrate.py status` shows `20261109000100_employee_current_job.sql` as `applied`.

### What it adds

| Object | What it does |
|---|---|
| `employee_job_as_of(empno, date)` | The job and department that apply to one employee on one date |
| `employee_current_job` (view) | Active employees with their job and department today |

### The rule

The job on a date is the row of that employee's **job history** with the **newest effective date on or before that date** (guide 3.5).

| Situation | Result |
|---|---|
| A change starts exactly on the date | The new job (the date is included) |
| A change is dated in the future | Ignored until its date arrives |
| The newest job history row was soft-deleted | Ignored, so the one before it applies |
| The date is before the employee's first job | No row (the view shows empty job columns) |
| The employee has left (separation date) | The last job held still shows |
| No date given | Today in the Philippines (Asia/Manila time) |

The view has **no salary column on purpose.** Salary is part of the job history and is shown only to users with the View Job History right (S3-DEV-08).

### For Developers: how to use it

```sql
-- Employee list for the User role (active employees, job today)
select empno, lastname, firstname, jobdesc, deptname, job_since, hiredate, sepdate
from employee_current_job
where lastname ilike $1 or firstname ilike $1 or empno ilike $1
order by lastname, firstname;

-- Employee list for Admins (all rows, including deleted)
select e.empno, e.lastname, e.firstname, e.is_deleted, e.stamp, j.jobdesc, j.deptname
from employee e
left join lateral employee_job_as_of(e.empno) j on true
order by e.lastname, e.firstname;

-- One employee's job and department today (profile header, S3-DEV-07)
select * from employee_job_as_of($1);

-- The same employee on any date
select * from employee_job_as_of($1, $2);
```

Rules:
- Show empty job columns as a dash. A newly created employee has no job until the first job history row is added.
- Do not read salary from these objects. Read it from `jobhistory`, and only when the user has the View Job History right (`hr.jhView`).
- Do not work out the current job in app code. Call the function, so every screen and report agrees.

### Check it worked (DB Admin)

**1. Every employee has a job today** (expected: `32` and `0`).

```sql
select count(*) as employees, count(*) filter (where jobcode is null) as without_job
from employee_current_job;
```

**2. Four sample employees.**

```sql
select empno, lastname, firstname, jobcode, jobdesc, deptcode, deptname, job_since
from employee_current_job where empno in ('00001', '00007', '00011', '00015') order by empno;
```

| empno | Name | Job | Department | Since |
|---|---|---|---|---|
| 00001 | Smith, John | PR2 Programmer 2 | IT Information Tech | 2010-12-01 |
| 00007 | Jenskin, Floyd | VP Vice president | IT Information Tech | 2011-03-31 |
| 00011 | Davis, Tom | PRES President | EXC Executive | 2010-06-30 |
| 00015 | Zulueta, Maggie | SA1 Sales Agent 1 | BR1 Sales Branch 1 | 2010-07-05 (left 2011-03-30; the last job still shows) |

**3. A job that changes over time.** Employee `00007` was an Analyst, then a Manager, then a Vice president.

```sql
select * from employee_job_as_of('00007', '2010-05-29');   -- no row (before the first job)
select * from employee_job_as_of('00007', '2011-01-01');   -- ANYS Analyst, IT, since 2010-05-30
select * from employee_job_as_of('00007', '2011-01-02');   -- MGR Manager, IT, since 2011-01-02
```

**4. Edge-case test.** It makes a throwaway employee with four job history rows, tries seven dates, and cancels itself, so nothing is saved. Run it as one block:

```sql
do $$
declare
    v_j1 text;  v_j2 text;  v_d1 text;  v_d2 text;
    d date;     v_job text; v_dept text;
    v_n int;    result text := '';
begin
    select min(jobcode)  into v_j1 from job;         select max(jobcode)  into v_j2 from job;
    select min(deptcode) into v_d1 from department;  select max(deptcode) into v_d2 from department;

    insert into employee (empno, lastname, firstname, gender, birthdate, hiredate)
    values ('ZE001', 'Test', 'Case', 'M', '1990-01-01', '2026-01-01');

    insert into jobhistory (empno, jobcode, effdate, salary, deptcode) values
        ('ZE001', v_j1, '2026-01-01', 50000, v_d1),
        ('ZE001', v_j2, '2026-06-01', 60000, v_d2),
        ('ZE001', v_j1, '2026-09-01', 99999, v_d1),     -- entered by mistake, deleted below
        ('ZE001', v_j1, '2027-01-01', 70000, v_d2);     -- a future change
    update jobhistory set is_deleted = true where empno = 'ZE001' and effdate = '2026-09-01';

    foreach d in array array['2025-12-31', '2026-01-01', '2026-05-31', '2026-06-01',
                             '2026-10-01', '2026-12-31', '2027-01-01']::date[]
    loop
        select jobcode, deptcode into v_job, v_dept from employee_job_as_of('ZE001', d);
        result := result || E'\n' || d::text || '  ->  '
               || coalesce(case v_job  when v_j1 then 'job1'  when v_j2 then 'job2'  end, 'none') || ' / '
               || coalesce(case v_dept when v_d1 then 'dept1' when v_d2 then 'dept2' end, 'none');
    end loop;

    select count(*) into v_n from employee_current_job where empno = 'ZE001';
    result := result || E'\nrows for this employee in the view: ' || v_n;

    raise exception E'TEST RESULT (rolled back, nothing saved):%', result;
end;
$$;
```

**Expected** (the editor shows it as an error, which is intended):

| As of | Result | Why |
|---|---|---|
| 2025-12-31 | none / none | Before the first job |
| 2026-01-01 | job1 / dept1 | The first change starts on this date |
| 2026-05-31 | job1 / dept1 | Still the first job |
| 2026-06-01 | job2 / dept2 | The second change starts on this date |
| 2026-10-01 | job2 / dept2 | The deleted 2026-09-01 row is ignored |
| 2026-12-31 | job2 / dept2 | The 2027 change has not started |
| 2027-01-01 | job1 / dept2 | The future change starts on this date |

The last line should say `rows for this employee in the view: 1`.

### Good to know

- **Dates in the sample data are all old** (the latest job change is 2012-06-30), so today's job is simply each employee's last row. The HR demo data (S3-DBA-05) adds a future change to show the difference.
- **Duplicate dates.** Two job history rows with the same employee and date but different jobs are allowed today. The function picks the higher job code so the result is stable. S3-DBA-02 adds the rule that stops them.
- **Deleted employees are not in the view.** Admins read the `employee` table and call the function (see the Admin example above).
- **Search speed.** The lookup reads one employee's job history, a handful of rows. The index added in S3-DBA-02 (employee and date, active rows only) also serves this lookup, and S3-DBA-06 will check whether anything more is needed.

### Common errors (S3-DBA-01)

| Error says | Cause |
|---|---|
| `function employee_job_as_of(...) does not exist` | The migration is not applied, or the call passes the wrong types. Pass a text employee number and a date. |
| `permission denied for function employee_job_as_of` | The call came through Supabase's public API. Use the server's `DATABASE_URL` connection. |
| An employee shows empty job columns | They have no job history on or before that date, or all their rows are soft-deleted |
| Test block: `duplicate key value` on `ZE001` | An earlier test row was committed by mistake. Soft-delete it and use a different code. |

### Rules (S3-DBA-01)

- Never edit a migration after it is merged. Fix a mistake with a new one.
- Job logic lives in the database. Do not rewrite it in app code.
- Do not add salary to the view. Salary visibility is enforced by the server with the View Job History right.

## END OF ADDENDUM S3-DBA-01


---

## ADDENDUM S3-DBA-02: Job history validation (no duplicate effective dates)

**Task:** Job history validation (no duplicate effective dates).
**For:** the DB Admin (apply and test), and Developers building the job history screens (S3-DEV-06, S3-DEV-07).

### Before you start

- S3-DBA-01 is applied.
- Run the pre-check below. It must return no rows.
- `python db/migrate.py status` shows `20261109000200_job_history_unique_effdate.sql` as `applied`.

```sql
select empno, effdate, count(*) as rows_on_that_date
from jobhistory where not is_deleted
group by empno, effdate having count(*) > 1;
```

The sample data has no such rows. If Developers or Testers have already added job history through the screens, check again. If rows appear, the migration stops and lists them, and nothing is applied. Correct or soft-delete the extra rows first.

### The rule

An employee can have **only one active job history row on a given date.**

| Situation | Result |
|---|---|
| Same employee, same date, a different job | **Refused** (this was allowed before) |
| Same employee, a different date | Accepted |
| A different employee, the same date | Accepted |
| Editing a row's date onto a date another active row uses | **Refused** |
| Deleting a row, then adding another row on its date | Accepted (a deleted row frees its date) |
| Restoring a deleted row whose date is now used by another active row | **Refused** |

### For Developers: the two errors to handle

Both come as error code `23505`. Tell them apart by the constraint name:

```js
try {
  await withUser(pool, req.session.user.email, (db) =>
    db.query('insert into jobhistory (empno, jobcode, effdate, salary, deptcode) values ($1, $2, $3, $4, $5)', [...])
  );
} catch (e) {
  if (e.code === '23505' && e.constraint === 'jobhistory_empno_effdate_uq') {
    return fieldError('effdate', 'This employee already has a job record starting on that date. Edit that record, or choose a different date.');
  }
  if (e.code === '23505' && e.constraint === 'jobhistory_pkey') {
    return fieldError('effdate', 'A deleted record with the same job and date exists. Restore it instead of adding a new one.');
  }
  throw e;
}
```

- `jobhistory_empno_effdate_uq` is the new rule.
- `jobhistory_pkey` appears when a **deleted** row has the same employee, job **and** date. Deleted rows still hold their key, so the screen should offer to restore (or edit) the deleted row.
- Show the same messages for **Edit** (changing a date) and **Restore**.
- Check in the app first, so users rarely see these errors: when the form's date is chosen, look for an existing active row for that employee on that date.

### Check it worked (DB Admin)

**1. The rule exists** (expected: 1 row).

```sql
select indexname, indexdef from pg_indexes
where schemaname = 'public' and indexname = 'jobhistory_empno_effdate_uq';
```

**2. Try every case.** This block makes two throwaway employees, tries ten steps, and cancels itself, so nothing is saved. Run it as one block:

```sql
do $$
declare
    v_j1 text;  v_j2 text;  v_d text;  v_c text;
    result text := '';
begin
    select min(jobcode)  into v_j1 from job;
    select max(jobcode)  into v_j2 from job;
    select min(deptcode) into v_d  from department;

    insert into employee (empno, lastname, firstname, gender, birthdate, hiredate) values
        ('ZE002', 'Test', 'One', 'M', '1990-01-01', '2026-01-01'),
        ('ZE003', 'Test', 'Two', 'F', '1990-01-01', '2026-01-01');

    -- 1. first row
    begin
        insert into jobhistory (empno, jobcode, effdate, salary, deptcode) values ('ZE002', v_j1, '2026-01-01', 50000, v_d);
        result := result || E'\n1  first row: accepted';
    exception when unique_violation then
        get stacked diagnostics v_c = constraint_name;
        result := result || E'\n1  first row: REFUSED (wrong) [' || v_c || ']';
    end;

    -- 2. same employee, same date, different job
    begin
        insert into jobhistory (empno, jobcode, effdate, salary, deptcode) values ('ZE002', v_j2, '2026-01-01', 60000, v_d);
        result := result || E'\n2  same date, other job: ACCEPTED (wrong)';
    exception when unique_violation then
        get stacked diagnostics v_c = constraint_name;
        result := result || E'\n2  same date, other job: refused [' || v_c || ']';
    end;

    -- 3. the identical row again
    begin
        insert into jobhistory (empno, jobcode, effdate, salary, deptcode) values ('ZE002', v_j1, '2026-01-01', 50000, v_d);
        result := result || E'\n3  identical row: ACCEPTED (wrong)';
    exception when unique_violation then
        get stacked diagnostics v_c = constraint_name;
        result := result || E'\n3  identical row: refused [' || v_c || ']';
    end;

    -- 4. a different date for the same employee
    begin
        insert into jobhistory (empno, jobcode, effdate, salary, deptcode) values ('ZE002', v_j2, '2026-06-01', 60000, v_d);
        result := result || E'\n4  different date: accepted';
    exception when unique_violation then
        get stacked diagnostics v_c = constraint_name;
        result := result || E'\n4  different date: REFUSED (wrong) [' || v_c || ']';
    end;

    -- 5. another employee on the same date as step 1
    begin
        insert into jobhistory (empno, jobcode, effdate, salary, deptcode) values ('ZE003', v_j1, '2026-01-01', 50000, v_d);
        result := result || E'\n5  other employee, same date: accepted';
    exception when unique_violation then
        get stacked diagnostics v_c = constraint_name;
        result := result || E'\n5  other employee, same date: REFUSED (wrong) [' || v_c || ']';
    end;

    -- 6. edit a row's date onto a date another row already uses
    begin
        update jobhistory set effdate = '2026-01-01' where empno = 'ZE002' and jobcode = v_j2 and effdate = '2026-06-01';
        result := result || E'\n6  edit a date onto a used date: ACCEPTED (wrong)';
    exception when unique_violation then
        get stacked diagnostics v_c = constraint_name;
        result := result || E'\n6  edit a date onto a used date: refused [' || v_c || ']';
    end;

    -- 7. delete the first row, then add another job on its date
    update jobhistory set is_deleted = true where empno = 'ZE002' and jobcode = v_j1 and effdate = '2026-01-01';
    begin
        insert into jobhistory (empno, jobcode, effdate, salary, deptcode) values ('ZE002', v_j2, '2026-01-01', 60000, v_d);
        result := result || E'\n7  after deleting the first row, other job on its date: accepted';
    exception when unique_violation then
        get stacked diagnostics v_c = constraint_name;
        result := result || E'\n7  after deleting the first row, other job on its date: REFUSED (wrong) [' || v_c || ']';
    end;

    -- 8. restore the deleted row (its date is now used)
    begin
        update jobhistory set is_deleted = false where empno = 'ZE002' and jobcode = v_j1 and effdate = '2026-01-01';
        result := result || E'\n8  restore onto a used date: ACCEPTED (wrong)';
    exception when unique_violation then
        get stacked diagnostics v_c = constraint_name;
        result := result || E'\n8  restore onto a used date: refused [' || v_c || ']';
    end;

    -- 9. add, delete, then add the same job and date again
    insert into jobhistory (empno, jobcode, effdate, salary, deptcode) values ('ZE003', v_j1, '2026-06-01', 50000, v_d);
    update jobhistory set is_deleted = true where empno = 'ZE003' and jobcode = v_j1 and effdate = '2026-06-01';
    begin
        insert into jobhistory (empno, jobcode, effdate, salary, deptcode) values ('ZE003', v_j1, '2026-06-01', 50000, v_d);
        result := result || E'\n9  same job and date as a deleted row: ACCEPTED (wrong)';
    exception when unique_violation then
        get stacked diagnostics v_c = constraint_name;
        result := result || E'\n9  same job and date as a deleted row: refused [' || v_c || ']';
    end;

    raise exception E'TEST RESULT (rolled back, nothing saved):%', result;
end;
$$;
```

**Expected** (the editor shows it as an error, which is intended):

| Step | Expected |
|---|---|
| 1 | accepted |
| 2 | refused `[jobhistory_empno_effdate_uq]` |
| 3 | refused (either `[jobhistory_pkey]` or `[jobhistory_empno_effdate_uq]` is correct, since the row breaks both) |
| 4 | accepted |
| 5 | accepted |
| 6 | refused `[jobhistory_empno_effdate_uq]` |
| 7 | accepted |
| 8 | refused `[jobhistory_empno_effdate_uq]` |
| 9 | refused `[jobhistory_pkey]` |

If step 2 says `ACCEPTED (wrong)`, the migration is not applied yet.

### Good to know

- **Deleting frees a date, but not the key.** A deleted row still holds its employee + job + date key. Adding the same job on the same date fails (step 9). Restore or edit the deleted row instead.
- **Restoring can fail** when another active row now uses the date (step 8). The screen should say so.
- **What this task does not check.** The sample data already follows these rules, but the database does not enforce them, and the task does not ask for them:
  - A job history date must not be before the hire date (no row breaks this today).
  - A job history date must not be after the separation date (none do).
  - The first row starts on the hire date (true for all 32 employees).

  If the team wants any of these enforced, ask for a separate task. The first two are simple to add. The third needs care, because new employees are created before their first job row.
- **Salary** already has a rule: it cannot be negative (`salary_ck`).
- The new index also speeds up the lookup in `employee_job_as_of()` (S3-DBA-01), because it lists an employee's active rows by date.

### Common errors (S3-DBA-02)

| Error says | Cause |
|---|---|
| `Cannot add the rule: these employees have more than one active job history row on the same date` | Existing duplicates. The message lists them. Correct or soft-delete the extra rows, then apply the migration again. |
| duplicate key ... `jobhistory_empno_effdate_uq` | Another active row for that employee uses that date |
| duplicate key ... `jobhistory_pkey` | A deleted row with the same employee, job and date exists. Restore it. |
| Test block: `duplicate key value` on `ZE002` | An earlier test row was committed by mistake. Soft-delete it and use a different code. |

### Rules (S3-DBA-02)

- Never edit a migration after it is merged. Fix a mistake with a new one.
- Validate in the form first. The database is the safety net.

## END OF ADDENDUM S3-DBA-02


---

## ADDENDUM S3-DBA-03: Link app_user.empno to employee

**Task:** Link `app_user.empno` to employee.
**For:** the DB Admin (apply and test), and Developers working on User Management and later screens that need to know which employee a user is.

### Before you start

- S1-DBA-03 (`app_user`) and S3-DBA-02 are applied.
- `python db/migrate.py status` shows `20261109000300_link_app_user_to_employee.sql` as `applied`.

### What it adds

| Change | Detail |
|---|---|
| `app_user.empno` | The employee this account belongs to. **Optional.** |
| Foreign key `app_user_empno_fk` | The employee must exist |
| Unique rule `app_user_empno_uq` | An employee can have **only one active account** |
| `app_user_active` (view) | Now also shows `empno`. It still never shows `password_hash`. |

### The rules (decisions made for the team)

| Question | Decision |
|---|---|
| Must every account be linked? | **No.** The team's superadmin accounts, and any user an Admin has not linked yet, have an empty `empno`. |
| Can two accounts point to the same employee? | **No**, if both are active |
| What if the account is deleted? | It frees the employee, so another account can be linked |
| Can a deleted account be restored? | Only if no other active account is linked to that employee now |
| Can an account be linked to a deleted employee? | The database allows it, so the Admin screen should offer **active employees only** |
| Who may set the link? | Admin and Superadmin only. This is checked in the server, never by the browser. |
| Is an employee with a linked account protected from deletion? | Handled in S3-DBA-04 |

Tell the team if any of these should change. They can all be reversed with a new migration.

### For Developers

**Who may set the link.** A user must never be able to choose their own employee. The link will later decide whose sales a user records, so only an Admin or Superadmin may set or change it.

**The employee drop-down** (active employees without an account yet):

```sql
select e.empno, e.lastname, e.firstname
from employee e
where not e.is_deleted
  and not exists (select 1 from app_user u where u.empno = e.empno and not u.is_deleted)
order by e.lastname, e.firstname;
```

**The User Management list** (show the employee's name next to the account):

```sql
select u.user_id, u.email, u.role_code, u.account_status, u.is_blocked, u.empno, e.lastname, e.firstname
from app_user_active u
left join employee e on e.empno = u.empno
order by u.email;
```

**Setting the link.** Use the transaction helper from the S1-DBA-06 addendum, and handle the two errors:

```js
try {
  await withUser(pool, req.session.user.email, (db) =>
    db.query('update app_user set empno = $1 where user_id = $2', [empno || null, userId])
  );
} catch (e) {
  if (e.code === '23505' && e.constraint === 'app_user_empno_uq') {
    return fieldError('empno', 'That employee already has an account.');
  }
  if (e.code === '23503' && e.constraint === 'app_user_empno_fk') {
    return fieldError('empno', 'That employee does not exist.');
  }
  throw e;
}
```

- Send `null` (not an empty string) to clear the link.
- The same two errors can appear when **restoring** an account.

### Check it worked (DB Admin)

**1. The column, the rule and the view.**

```sql
select column_name, data_type, character_maximum_length, is_nullable
from information_schema.columns
where table_schema = 'public' and table_name = 'app_user' and column_name = 'empno';   -- varchar(5), YES

select conname from pg_constraint where conname = 'app_user_empno_fk';                  -- 1 row
select indexname from pg_indexes where indexname = 'app_user_empno_uq';                 -- 1 row

select column_name from information_schema.columns
where table_schema = 'public' and table_name = 'app_user_active' and column_name in ('empno', 'password_hash');   -- only empno
```

**2. Existing accounts are untouched** (all `empno` values are empty until someone links them):

```sql
select count(*) as accounts, count(empno) as linked from app_user;
```

**3. Try every case.** This block makes a throwaway employee and accounts, tries eight steps, and cancels itself, so nothing is saved. Run it as one block:

```sql
do $$
declare
    v_c text;  v_e text;  result text := '';
begin
    insert into employee (empno, lastname, firstname, gender, birthdate, hiredate)
    values ('ZE004', 'Test', 'Four', 'M', '1990-01-01', '2026-01-01');

    -- 1. an account with no link
    begin
        insert into app_user (email, first_name, last_name) values ('link-1@example.com', 'A', 'One');
        result := result || E'\n1  account without a link: accepted';
    exception when others then
        result := result || E'\n1  account without a link: REFUSED (wrong) [' || SQLSTATE || ']';
    end;

    -- 2. an account linked to the employee
    begin
        insert into app_user (email, first_name, last_name, empno) values ('link-2@example.com', 'B', 'Two', 'ZE004');
        result := result || E'\n2  linked account: accepted';
    exception when others then
        result := result || E'\n2  linked account: REFUSED (wrong) [' || SQLSTATE || ']';
    end;

    -- 3. a second account for the same employee
    begin
        insert into app_user (email, first_name, last_name, empno) values ('link-3@example.com', 'C', 'Three', 'ZE004');
        result := result || E'\n3  second account, same employee: ACCEPTED (wrong)';
    exception when unique_violation then
        get stacked diagnostics v_c = constraint_name;
        result := result || E'\n3  second account, same employee: refused [' || v_c || ']';
    end;

    -- 4. a link to an employee that does not exist
    begin
        insert into app_user (email, first_name, last_name, empno) values ('link-4@example.com', 'D', 'Four', 'ZZZZZ');
        result := result || E'\n4  unknown employee: ACCEPTED (wrong)';
    exception when foreign_key_violation then
        get stacked diagnostics v_c = constraint_name;
        result := result || E'\n4  unknown employee: refused [' || v_c || ']';
    end;

    -- 5. a second account with no link (empty values do not count as duplicates)
    begin
        insert into app_user (email, first_name, last_name) values ('link-5@example.com', 'E', 'Five');
        result := result || E'\n5  another account without a link: accepted';
    exception when others then
        result := result || E'\n5  another account without a link: REFUSED (wrong) [' || SQLSTATE || ']';
    end;

    -- 6. delete the first linked account, then link another one to the employee
    update app_user set is_deleted = true where email = 'link-2@example.com';
    begin
        insert into app_user (email, first_name, last_name, empno) values ('link-6@example.com', 'F', 'Six', 'ZE004');
        result := result || E'\n6  after deleting the first linked account, link another: accepted';
    exception when unique_violation then
        get stacked diagnostics v_c = constraint_name;
        result := result || E'\n6  after deleting the first linked account, link another: REFUSED (wrong) [' || v_c || ']';
    end;

    -- 7. restore the deleted account (the employee is now linked elsewhere)
    begin
        update app_user set is_deleted = false where email = 'link-2@example.com';
        result := result || E'\n7  restore onto a linked employee: ACCEPTED (wrong)';
    exception when unique_violation then
        get stacked diagnostics v_c = constraint_name;
        result := result || E'\n7  restore onto a linked employee: refused [' || v_c || ']';
    end;

    -- 8. the view shows the link
    select empno into v_e from app_user_active where email = 'link-6@example.com';
    result := result || E'\n8  empno shown by app_user_active: ' || coalesce(v_e, 'NULL');

    raise exception E'TEST RESULT (rolled back, nothing saved):%', result;
end;
$$;
```

**Expected** (the editor shows it as an error, which is intended):

| Step | Expected |
|---|---|
| 1 | accepted |
| 2 | accepted |
| 3 | refused `[app_user_empno_uq]` |
| 4 | refused `[app_user_empno_fk]` |
| 5 | accepted |
| 6 | accepted |
| 7 | refused `[app_user_empno_uq]` |
| 8 | `ZE004` |

### Good to know

- **A deleted employee can still be linked.** The database cannot compare two tables in a simple rule. The Admin screen must offer active employees only (the drop-down above does). The same gap exists elsewhere, for example a sale for a deleted customer.
- **A separated employee can still have an account.** Nothing links the separation date to the account. Blocking or deleting the account of someone who left is an Admin decision.
- **The link carries no rights.** It only says which employee the account is. Rights still come from the role and the Rights dialog.
- **No audit logging yet.** Changes to `empno` update the account's stamp (`EDIT <who>`), but `audit_log` is not attached to `app_user`. That is still an open decision.

### Common errors (S3-DBA-03)

| Error says | Cause |
|---|---|
| duplicate key ... `app_user_empno_uq` | Another active account is linked to that employee |
| violates foreign key ... `app_user_empno_fk` | There is no employee with that number |
| `value too long for type character varying(5)` | The employee number has more than 5 characters |
| Test block: `duplicate key value` on `link-1@example.com` | An earlier test row was committed by mistake. Soft-delete it and use a different email. |

### Rules (S3-DBA-03)

- Never edit a migration after it is merged. Fix a mistake with a new one.
- Only the server, for an Admin or Superadmin, sets the link.

## END OF ADDENDUM S3-DBA-03


---

## ADDENDUM S3-DBA-04: Child-record delete checks for employee, department and job

**Task:** Verify child-record delete checks for employee, department, job.
**For:** the DB Admin (apply and test), and Developers building HR delete and restore (S3-DEV-04, S3-DEV-05, S3-DEV-06).

### Before you start

- S2-DBA-04 and S3-DBA-03 are applied.
- `python db/migrate.py status` shows `20261110000100_employee_department_job_delete_checks.sql` as `applied`.

### The rules

A row is "deleted" by setting `is_deleted = true`. The database refuses that while the row still has **active** (not deleted) child rows:

| Parent | Refused while it has active | Allowed when |
|---|---|---|
| `employee` | job history, sales, **or a linked account** (`app_user.empno`) | none of those are active |
| `department` | job history rows that use it | none are active |
| `job` | job history rows that use it | none are active |

Restoring is never blocked. Hard deletes (`DELETE`) are always refused.

### What this task changes

Checking every table that points to employee, department or job showed the check missed one: **a linked account** (added in S3-DBA-03). Without it, an employee could be deleted while an account still points to them.

| Change | Why |
|---|---|
| Employee check now also counts active linked accounts | The missing child |
| `DETAIL` says what is blocking, e.g. `2 active job history row(s), 16 active sale(s) and 0 active account(s) still exist for this employee.` | The screen can show a useful reason |
| Indexes `jobhistory_deptcode_ix`, `jobhistory_jobcode_ix`, `sales_empno_ix` | The checks look up job history by department and job, and sales by employee |

The error is the same as for customers and products: code `23503`, constraint `has_active_children`. The customer, product and sales checks are unchanged.

### For Developers: showing the refusal

```js
try {
  await withUser(pool, req.session.user.email, (db) =>
    db.query('update employee set is_deleted = true where empno = $1', [empno])
  );
} catch (e) {
  if (e.code === '23503' && e.constraint === 'has_active_children') {
    return res.status(409).json({ ok: false, message: 'This employee cannot be deleted yet.', detail: e.detail });
  }
  throw e;
}
```

- Test **both** `e.code` and `e.constraint`. `23503` is also used for ordinary foreign key errors.
- Show `e.detail` on screen so the user knows what to remove first.
- Use `409 Conflict`, not `500`.
- **To record that someone left, use the separation date, not Delete.** An employee who has made sales can never be deleted, because those sales belong to them (the guide's "two different inactive ideas" box, 2.3). The employee screen should say this.

### Testing deletes: the sample data is almost all protected

| | Count | Deletable right now |
|---|---|---|
| Employees | 32 | **0** (all have job history, and 14 also have sales) |
| Departments | 8 | **0** (all are used) |
| Jobs | 14 | **1** (`HRS` HR Specialist is unused) |

Real examples of the refusal:

| Try to delete | Message |
|---|---|
| Employee `00001` | `Cannot delete employee row: 2 active related record(s) still exist.` Detail: 2 job history, 0 sales, 0 accounts |
| Employee `00021` | `... 18 active related record(s) ...` Detail: 2 job history, 16 sales, 0 accounts |
| Department `IT` | `... 7 active related record(s) ...` |
| Job `SA1` | `... 13 active related record(s) ...` |

To test a successful delete, **create a new employee, department or job** in the screen and delete that one. To delete an employee that has job history, delete its job history rows first.

### Check it worked (DB Admin)

**1. Every table that points to these three is checked.** This lists the foreign keys, so a missing check shows up:

```sql
select conrelid::regclass as child_table, conname as foreign_key, confrelid::regclass as parent_table
from pg_constraint
where contype = 'f' and confrelid in ('employee'::regclass, 'department'::regclass, 'job'::regclass)
order by parent_table::text, child_table::text;
```

Expected: **5 rows**:

| child_table | parent_table | Checked by |
|---|---|---|
| `jobhistory` | `department` | department check |
| `app_user` | `employee` | employee check (new) |
| `jobhistory` | `employee` | employee check |
| `sales` | `employee` | employee check |
| `jobhistory` | `job` | job check |

If a sixth row ever appears, a new table points at one of these, and the check in `trg_check_children()` needs a new branch.

**2. The new indexes exist** (expected: 3 rows).

```sql
select indexname from pg_indexes
where schemaname = 'public' and indexname in ('jobhistory_deptcode_ix', 'jobhistory_jobcode_ix', 'sales_empno_ix');
```

**3. Try every case.** This block creates throwaway rows, tries each case, and cancels itself, so nothing is saved. Run it as one block:

```sql
do $$
declare
    result text := '';
    v_c text;  v_d text;
    v_emp text;  v_dept text;  v_job text;  v_cust text;
    v_dept_any text;  v_job_any text;
begin
    select min(empno)    into v_emp  from jobhistory where not is_deleted;
    select min(deptcode) into v_dept from jobhistory where not is_deleted;
    select min(jobcode)  into v_job  from jobhistory where not is_deleted;
    select custno        into v_cust from customer where not is_deleted order by custno limit 1;
    select min(deptcode) into v_dept_any from department;
    select min(jobcode)  into v_job_any  from job;

    -- 1. an employee that has job history
    begin
        update employee set is_deleted = true where empno = v_emp;
        result := result || E'\n1  employee with job history: DELETED (wrong)';
    exception when foreign_key_violation then
        get stacked diagnostics v_c = constraint_name, v_d = pg_exception_detail;
        result := result || E'\n1  employee with job history: refused [' || v_c || '] ' || v_d;
    end;

    -- 2. an employee that has a sale only
    insert into employee (empno, lastname, firstname, gender, birthdate, hiredate) values ('ZE006', 'Test', 'Six', 'M', '1990-01-01', '2026-01-01');
    insert into sales (transno, salesdate, custno, empno) values ('ZS000003', current_date, v_cust, 'ZE006');
    begin
        update employee set is_deleted = true where empno = 'ZE006';
        result := result || E'\n2  employee with a sale: DELETED (wrong)';
    exception when foreign_key_violation then
        get stacked diagnostics v_c = constraint_name, v_d = pg_exception_detail;
        result := result || E'\n2  employee with a sale: refused [' || v_c || '] ' || v_d;
    end;

    -- 3. an employee with nothing attached
    insert into employee (empno, lastname, firstname, gender, birthdate, hiredate) values ('ZE007', 'Test', 'Seven', 'F', '1990-01-01', '2026-01-01');
    begin
        update employee set is_deleted = true where empno = 'ZE007';
        result := result || E'\n3  employee with nothing attached: deleted (ok)';
    exception when others then
        result := result || E'\n3  employee with nothing attached: refused (wrong) [' || SQLSTATE || '] ' || SQLERRM;
    end;

    -- 4. an employee whose only job history row is deleted
    insert into employee (empno, lastname, firstname, gender, birthdate, hiredate) values ('ZE008', 'Test', 'Eight', 'M', '1990-01-01', '2026-01-01');
    insert into jobhistory (empno, jobcode, effdate, salary, deptcode) values ('ZE008', v_job_any, '2026-01-01', 50000, v_dept_any);
    update jobhistory set is_deleted = true where empno = 'ZE008';
    begin
        update employee set is_deleted = true where empno = 'ZE008';
        result := result || E'\n4  employee whose job history is deleted: deleted (ok)';
    exception when others then
        result := result || E'\n4  employee whose job history is deleted: refused (wrong) [' || SQLSTATE || '] ' || SQLERRM;
    end;

    -- 5. an employee with a linked account: refused, then allowed once the account is deleted
    insert into employee (empno, lastname, firstname, gender, birthdate, hiredate) values ('ZE009', 'Test', 'Nine', 'F', '1990-01-01', '2026-01-01');
    insert into app_user (email, first_name, last_name, empno) values ('del-1@example.com', 'Del', 'One', 'ZE009');
    begin
        update employee set is_deleted = true where empno = 'ZE009';
        result := result || E'\n5a employee with a linked account: DELETED (wrong)';
    exception when foreign_key_violation then
        get stacked diagnostics v_c = constraint_name, v_d = pg_exception_detail;
        result := result || E'\n5a employee with a linked account: refused [' || v_c || '] ' || v_d;
    end;
    update app_user set is_deleted = true where email = 'del-1@example.com';
    begin
        update employee set is_deleted = true where empno = 'ZE009';
        result := result || E'\n5b same employee after the account is deleted: deleted (ok)';
    exception when others then
        result := result || E'\n5b same employee after the account is deleted: refused (wrong) [' || SQLSTATE || '] ' || SQLERRM;
    end;

    -- 6. a department that is in use
    begin
        update department set is_deleted = true where deptcode = v_dept;
        result := result || E'\n6  department in use: DELETED (wrong)';
    exception when foreign_key_violation then
        get stacked diagnostics v_c = constraint_name, v_d = pg_exception_detail;
        result := result || E'\n6  department in use: refused [' || v_c || '] ' || v_d;
    end;

    -- 7. a department nobody uses
    insert into department (deptcode, deptname) values ('ZD1', 'Test department');
    begin
        update department set is_deleted = true where deptcode = 'ZD1';
        result := result || E'\n7  unused department: deleted (ok)';
    exception when others then
        result := result || E'\n7  unused department: refused (wrong) [' || SQLSTATE || '] ' || SQLERRM;
    end;

    -- 8. a job that is in use
    begin
        update job set is_deleted = true where jobcode = v_job;
        result := result || E'\n8  job in use: DELETED (wrong)';
    exception when foreign_key_violation then
        get stacked diagnostics v_c = constraint_name, v_d = pg_exception_detail;
        result := result || E'\n8  job in use: refused [' || v_c || '] ' || v_d;
    end;

    -- 9. a job nobody uses
    insert into job (jobcode, jobdesc) values ('ZJ01', 'Test job');
    begin
        update job set is_deleted = true where jobcode = 'ZJ01';
        result := result || E'\n9  unused job: deleted (ok)';
    exception when others then
        result := result || E'\n9  unused job: refused (wrong) [' || SQLSTATE || '] ' || SQLERRM;
    end;

    raise exception E'TEST RESULT (rolled back, nothing saved):%', result;
end;
$$;
```

**Expected** (the editor shows it as an error, which is intended):

| Line | Expected |
|---|---|
| 1 | refused `[has_active_children]`, detail with job history rows and 0 accounts |
| 2 | refused `[has_active_children]`, detail `0 active job history row(s), 1 active sale(s) and 0 active account(s)` |
| 3 | deleted (ok) |
| 4 | deleted (ok) |
| 5a | refused `[has_active_children]`, detail `... 1 active account(s) ...` |
| 5b | deleted (ok) |
| 6 | refused `[has_active_children]`, detail `N active job history row(s) still use this department.` |
| 7 | deleted (ok) |
| 8 | refused `[has_active_children]`, detail `N active job history row(s) still use this job.` |
| 9 | deleted (ok) |

If line 5a says `DELETED (wrong)`, the migration is not applied yet.

### Findings from the check

1. **Employees who have made sales cannot be deleted.** All 14 employees with sales are permanently protected unless every one of those sales is deleted first, which would change the sales records. Use the separation date to record that someone left.
2. **Deleting an employee takes steps.** Remove (soft-delete) their job history rows and any linked account first. The screen should list what is blocking, using `e.detail`.
3. **Children can still be added under a deleted parent.** A new job history row for a deleted employee, job or department is accepted, and so is linking an account to a deleted employee. The same gap exists for customers and products. The forms should offer active records only (`employee_current_job`, and the active views). A database rule can be a separate task.
4. **Restore is not checked** against the parent, for the same reason.

### Common errors (S3-DBA-04)

| Error says | Cause |
|---|---|
| `Cannot delete employee row: N active related record(s) still exist.` | The rule working as intended. Remove the related rows first. |
| `Cannot delete department row: ...` or `... job row: ...` | Active job history rows still use it |
| `Hard delete/truncate not allowed on employee. Use UPDATE ... SET is_deleted = true.` (code `P0001`) | A real `DELETE` was tried. Set `is_deleted = true` instead. |
| Test line 1 says `DELETED (wrong)` | The employee picked has no active job history. Use one that has. |
| `column "empno" does not exist` when applying | S3-DBA-03 is not applied. Apply it first. |

### Rules (S3-DBA-04)

- Never edit a migration after it is merged. Fix a mistake with a new one.
- The app must show the reason. A silent failure on the Delete button looks like a bug.

## END OF ADDENDUM S3-DBA-04


---

## ADDENDUM S3-DBA-05: HR demo data

**Task:** HR demo data.
**For:** the DB Admin (apply and check). Testers use `SPRINT3_TEST_DATA_ASSUMPTIONS.md`.

### Before you start

- S3-DBA-02 and S3-DBA-04 are applied.
- `python db/migrate.py status` shows `20261110000200_hr_demo_data.sql` as `applied`.

### What it adds

The sample data stays as the base. This file adds only the cases the sample data cannot show:

| Case | Added |
|---|---|
| Deleted department, job and employee (Restore, Inactive tab) | `DP2`, `DJ03`, `E0003` |
| Departments and jobs that can be deleted | `DP3`, `DJ04` |
| An employee who left but is still an active record | `E0002` |
| An employee who left and is also deleted (like the guide's E-004) | `E0003` |
| An employee with no job yet (a dash) | `E0004` |
| A future-dated job change | `E0001` (Department Head from 2027-02-01) |
| A job history row entered by mistake and deleted | `E0008` (2026-10-01) |
| Salary boundaries | `E0006` (0.00), `E0007` (99,999,999.99) |
| Distinctive salaries to spot a leak | `E0001`, `E0005`, `E0007`, `E0008` |
| `'`, `-`, `_` and `%` in names (search escaping) | `E0004`, `E0005`, `E0006` |
| Longest allowed values | `DP3`, `DJ04`, `E0007` |

Codes start with `E`, `DP` and `DJ` so they are easy to tell apart from the sample data. All names are fictional. No sales and no accounts are added.

### Check it worked (right after applying)

```sql
select 'employees' as what, count(*) filter (where not is_deleted) as active,
       count(*) filter (where is_deleted) as inactive, count(*) as total from employee
union all
select 'departments', count(*) filter (where not is_deleted), count(*) filter (where is_deleted), count(*) from department
union all
select 'jobs', count(*) filter (where not is_deleted), count(*) filter (where is_deleted), count(*) from job
union all
select 'job history rows', count(*) filter (where not is_deleted), count(*) filter (where is_deleted), count(*) from jobhistory;
```

Expected: employees **39 / 1 / 40**, departments **10 / 1 / 11**, jobs **18 / 1 / 19**, job history rows **63 / 2 / 65**. These numbers only hold until someone changes the data.

```sql
select empno, lastname, jobcode, deptcode, job_since
from employee_current_job where empno in ('E0001', 'E0004', 'E0008') order by empno;
-- E0001  DJ02 DP1  2026-07-01     (Team Lead until 2027-02-01)
-- E0004  empty job columns        (a new hire with no job yet)
-- E0008  DJ02 DP1  2026-05-01     (the deleted 2026-10-01 row is ignored)

select * from employee_job_as_of('E0001', '2027-02-01');
-- DJ05 Department Head, DP1, since 2027-02-01
```

### Good to know

- **Rows cannot be hard-deleted**, so these rows stay. Keep the demo set small, and add more only through a new migration.
- **The future job change goes stale.** After 2027-02-01, `E0001`'s current job becomes Department Head, and the Testers' expected values change.
- **The job history dates obey the one-job-per-date rule** (S3-DBA-02). The first row of each employee starts on the hire date, no row is dated before the hire date or after the separation date, and the deleted employee has no active children.
- **The stamp reads `system`** (like the sample data), because the file sets the audit name for its own transaction.
- **The account link has no screen in Sprint 3.** The database rule that protects a linked employee from deletion is tested here by the DB Admin (S3-DBA-04), not by the Testers.

### Common errors (S3-DBA-05)

| Error says | Cause |
|---|---|
| violates foreign key | A department or job code does not exist. The file inserts them first, so check the order if the file was edited. |
| duplicate key ... `jobhistory_empno_effdate_uq` | A job history row shares a date with another row of the same employee. S3-DBA-02 must be applied. |
| `Cannot delete ... row` | A row is deleted before everything that points to it. Delete the job history rows first. |
| The counts differ from the table above | Someone changed the data after the file was applied |

### Rules (S3-DBA-05)

- Never edit a migration after it is merged. Fix a mistake with a new one.
- Never put real people, real salaries or real company data in demo data.

## END OF ADDENDUM S3-DBA-05


---

## ADDENDUM S3-DBA-06: Indexes and backup/restore script

**Task:** Indexes and backup/restore script.
**For:** the DB Admin. Developers only need the search advice at the end.

This task has three parts:

| Part | What it is |
|---|---|
| A. Employee search indexes | `20261111000100_employee_search_indexes.sql` |
| B. Performance check, extended | `db/test_search_performance.py` now also covers the employee search and the current-job lookup |
| C. Backup and restore | `db/backup_restore.py` |

---

### A. Employee search indexes

The employee list (S3-DEV-03) searches employee number, last name and first name with `ilike '%text%'`. Same as the customer and product search (S2-DBA-01), every searched column gets a trigram index, because PostgreSQL can only use the indexes for an `OR` if **every** column in it has one.

| Index | Column |
|---|---|
| `employee_empno_trgm_ix` | `employee.empno` |
| `employee_lastname_trgm_ix` | `employee.lastname` |
| `employee_firstname_trgm_ix` | `employee.firstname` |

Not added on purpose: the department and job lists (tiny, no search), job history lookups (already covered by the primary key and the S3-DBA-02 index), the delete-check lookups (S3-DBA-04 added those), and sorting by name (the table is small).

If a Developer adds another column to the employee search, tell the DB Admin so it gets an index too.

**Check it** (expected: 3 rows):

```sql
select tablename, indexname from pg_indexes
where schemaname = 'public' and indexname like 'employee\_%\_trgm\_ix' order by indexname;
```

### B. The performance check, extended

```bash
python db/test_search_performance.py
```

It now also builds temporary copies of `employee` and `jobhistory` (25000 employees and 75000 job history rows by default), and adds three employee search rows and one lookup row. All of it is rolled back, like before.

| New row | Healthy result |
|---|---|
| Employee search, rare text | `yes`, or `if forced` (see below). Much faster than "no index" either way. |
| Employee search, no match | `yes` or `if forced` |
| Employee search, 1 character | `no` (expected: trigram indexes need 3 characters) |
| Employee list: current job for 50 employees | `yes` or `if forced` |

The script now ends with **four PASS lines** and exits with code 0. A check passes when an index **can** serve the query. `if forced` in the last column means PostgreSQL preferred a plain scan on its own, which is normal at modest table sizes, but used the index when plain scans were switched off, so the index works and the line still PASSes. Only `no` is a real problem. It also prints the indexes it copied from the real tables, and under every FAIL it says why (for example a missing migration) and what the planner chose. A FAIL means:

| FAIL | Do this |
|---|---|
| A rare employee search cannot use an index | Read the line under FAIL. If it says the real employee table has fewer than 3 search indexes, apply `20261111000100_employee_search_indexes.sql` and run the check again. If the indexes exist, ask the Developer for the exact search SQL and compare its columns. |
| The current-job lookup cannot use an index | The lines under FAIL show what the planner chose, normally and with plain scans switched off. If both are plain scans, the S3-DBA-02 index is not serving the lookup. Add a new migration with `create index jobhistory_empno_effdate_desc_ix on jobhistory (empno, effdate desc) where not is_deleted;` and run the check again. |

Read the table the same way as in the S2-DBA-06 addendum: compare the "indexes" and "no index" columns with each other. I have not run it on the real database, so put the result table in your PR.

---

### C. Backup and restore

#### Why

Rows can never be hard-deleted here, and a bad migration or a wrong bulk update cannot simply be undone. A backup is your own copy of the whole database. Check what automatic backups your Supabase plan includes. This script gives you a copy of your own either way.

#### One-time setup

1. **Install the PostgreSQL client tools.** You need `pg_dump` and `pg_restore` (no Docker, and no database server). Check:
   ```bash
   pg_dump --version
   pg_restore --version
   ```
   If they are not found:
   - Windows: install PostgreSQL from postgresql.org (only the "Command Line Tools" are needed), then add its `bin` folder (for example `C:\Program Files\PostgreSQL\16\bin`) to PATH and open a **new** terminal.
   - Mac: `brew install libpq`, then `brew link --force libpq`.
   - Linux: `sudo apt install postgresql-client`.

   `pg_dump` must be the **same version as the database or newer**. The script checks this and says so.
2. **Keep backups out of Git.** Add this line to `.gitignore`. The script refuses to make a backup until it is there:
   ```
   backups/
   ```
3. **Create a second database to practise on.** A second free Supabase project is enough. Never use the team's database for this.
4. **Tell the script about it.** Add this line to your `.env` (the Session pooler string of the **second** project) and to `.env.example` with a placeholder:
   ```
   RESTORE_DATABASE_URL=postgresql://postgres.SECOND_PROJECT_REF:PASSWORD@aws-0-REGION.pooler.supabase.com:5432/postgres
   ```

#### Commands

```bash
python db/backup_restore.py backup --dry-run                     # show the command, run nothing
python db/backup_restore.py backup                               # backups/hope_YYYYMMDD_HHMMSS.dump + .counts.json
python db/backup_restore.py restore backups/FILE.dump --dry-run  # show the command, run nothing
python db/backup_restore.py restore backups/FILE.dump --yes      # restore into the SECOND database
python db/backup_restore.py restore backups/FILE.dump --yes --clean   # replace what is already in the second database
python db/backup_restore.py verify backups/FILE.dump             # compare row counts again, any time
```

#### Safety rules built into the script

| Rule | How |
|---|---|
| A restore never goes into the team database | It needs its own `RESTORE_DATABASE_URL`, and refuses if that points to the same Supabase project as `DATABASE_URL`, even through a different host |
| A restore must be confirmed | It does nothing without `--yes` |
| It will not overwrite by accident | It refuses a target that already has tables unless you add `--clean` |
| Passwords stay off the command line | They are passed through environment settings, never in the command or on screen |
| Backups stay out of Git | It refuses to run if `backups/` is not ignored |
| Old tools are caught | It refuses if `pg_dump` is older than the database |

#### What a backup holds

The `public` schema (tables, data, views, functions, triggers, indexes, row-level security and access rights) and the `supabase_migrations` history, so `python db/migrate.py status` still shows everything as applied after a restore. Next to the dump, a `.counts.json` file records how many rows each table had. `verify` compares the restored database with it.

**Not in a backup, so do these again after restoring into a new project:**

| Not included | What to do |
|---|---|
| The database webhook on `app_user` (it is a trigger that calls a Supabase function) | Create it again (Integrations, Database Webhooks). `pg_restore` will report one error for it. That is expected. |
| Edge Functions and their secrets | Deploy and set them again |
| `.env` files and GitHub secrets | Update `DATABASE_URL` everywhere (each person's `.env`, and the GitHub secret if used) |
| Supabase dashboard settings and any Supabase Auth users | Not used by this app. Set the dashboard settings again by hand. |

#### The restore drill (do this once, and put the output in your PR)

1. `python db/backup_restore.py backup`
2. `python db/backup_restore.py restore backups/FILE.dump --yes`
3. Check the last lines say **`PASS  Every table has the same number of rows as the backup.`**
4. Point a copy of `.env` at the second database and run `python db/migrate.py status`. Everything should show as `applied`.
5. In the second database's SQL Editor, check the protections came back (expected: the first returns 0 rows, the other two return the numbers shown):
   ```sql
   select grantee, table_name from information_schema.role_table_grants
   where table_schema = 'public' and table_name like '%\_active' and grantee in ('anon', 'authenticated');   -- 0 rows
   select count(*) from pg_tables where schemaname = 'public' and rowsecurity;                              -- every table
   select count(*) from audit_log;                                                                          -- same as the team database
   ```

#### If the team database is ever lost

1. Create a **new** Supabase project.
2. Put its connection string in `RESTORE_DATABASE_URL`.
3. `python db/backup_restore.py restore backups/LATEST.dump --yes`, then check for `PASS`.
4. Switch everyone's `DATABASE_URL` to the new project, and update the GitHub secret if one is used.
5. Do the "not included" list above, and run the lock-down checks from step 5.

The script cannot restore into the team database, on purpose. Replacing it with a new project is the safe way.

#### How often

Before each sprint review and before any risky migration or bulk change. Keep the last three or so, and delete older ones.

#### Keep backups private

A backup holds **password hashes, personal data and salaries**. Do not commit it, email it, or put it in the group chat. Keep it on your own computer or in a private place the team trusts, and delete copies you no longer need.

### Common errors (S3-DBA-06)

| Error says | Cause |
|---|---|
| `pg_dump was not found` | The PostgreSQL client tools are not installed, or not on PATH. Open a new terminal after adding them. |
| `pg_dump is version N but the database is version M` | Install a newer client (same version as the database or newer) |
| `The backups/ folder is not in .gitignore` | Add the line `backups/` to `.gitignore` |
| `RESTORE_DATABASE_URL is missing` | Add it to `.env` (the second database) |
| `REFUSED: RESTORE_DATABASE_URL points to the same database` | It names the team project. Use the second project's string. |
| `already has N table(s) in 'public'` | The second database is not empty. Use `--clean`, or a fresh project. |
| `password authentication failed` or a timeout | A wrong password, or you used the Direct connection instead of the Session pooler |
| `Restore finished with errors` | Read the messages. A missing webhook function or role is expected. Anything else, check with `verify`. |
| `FAIL ... table(s) differ` | A table has a different row count than the backup. If people edited the database while the backup ran, run it again at a quiet time. |

### Advice for Developers (search)

- Require at least 3 characters before searching the employee list, wait for a pause in typing, and page the results (see the S2-DBA-06 addendum).
- Search only the indexed columns: employee number, last name, first name.

### Rules (S3-DBA-06)

- Never add or drop an index by hand in the dashboard. Use a migration.
- Never restore into the team database, and never commit a backup.
- Never edit a migration after it is merged. Fix a mistake with a new one.

## END OF ADDENDUM S3-DBA-06


---

## ADDENDUM S4-DBA-01: Sales totals and line amounts

**Task:** Query: sales totals and line amounts (`S4-DBA-01`).
**Migration file:** `supabase/migrations/20261112000100_sales_totals_and_line_amounts.sql`
**For:** the **DB Admin** (apply, verify, and lock down), **Developers** (building Sales list, Sale Details, Payments, and Reports in `S4-DEV-01`–`S4-DEV-07`), and **Testers** (verifying line amounts, historical prices, and totals in `S4-TST-01`–`S4-TST-05`).



---

### Before you start

* Sprints 1–3 DB Admin migrations must be applied—specifically `20261031000100_hope_base_tables.sql`, `20261031000300_hope_audit_soft_delete.sql`, `20261031000400_hope_lock_down_public_api.sql`, `20261104000100_customer_product_indexes.sql`, and `20261104000200_price_as_of.sql`.
* Check migration status:
```bash
python db/migrate.py status

```


`20261112000100_sales_totals_and_line_amounts.sql` must show as `applied`. If it shows `PENDING`, run `python db/migrate.py`.

---

### What it adds

Because `salesdetail` only stores `(transno, prodcode, quantity)` and product prices change over time in `pricehist`, this migration adds database-level views and a helper function so every screen and report calculates prices and totals identically:

| Object | Type | What it does |
| --- | --- | --- |
| `salesdetail_amounts` | View | Active line items (`salesdetail` + `sales` + `product`) with historical `unitprice` resolved via `price_as_of(prodcode, salesdate)` and computed `line_amount` (`numeric(12,2)`). |
| `sales_totals` | View | Active sales headers joined with `customer` and `employee`, plus aggregated `line_count`, `total_quantity`, and `total_amount` (`numeric(12,2)`). |
| `sales_total_amount(transno)` | Function | Returns the active `total_amount` (`numeric(12,2)`) for a single transaction number (`0.00` if it has no active lines). |

### The calculation rules

| Situation | Result |
| --- | --- |
| Unit price on a line item | Resolved using `price_as_of(sd.prodcode, s.salesdate)` — **never** today's current price. |
| Line amount formula | `ROUND(COALESCE(sd.quantity, 0) * COALESCE(unitprice, 0), 2)::numeric(12,2)` |
| Line item is soft-deleted (`salesdetail.is_deleted = true`) | Excluded from `salesdetail_amounts`, `line_count`, `total_quantity`, and `total_amount`. |
| Sale header is soft-deleted (`sales.is_deleted = true`) | Excluded from both `salesdetail_amounts` and `sales_totals`. |
| Active sale header has 0 active line items | Still appears in `sales_totals` with `line_count = 0`, `total_quantity = 0.00`, and `total_amount = 0.00`. |
| Product has no price on or before `salesdate` | `unitprice` is `NULL` in `salesdetail_amounts` and contributes `0.00` to `line_amount` / `total_amount`. |

---

### 1. For the DB Admin: Apply, check, and verify

#### Step 1: Apply the migration

```bash
python db/migrate.py

```

#### Step 2: Check objects and API lockdown (SQL Editor, read-only)

```sql
-- 1. Confirm both views and the helper function exist
select table_name from information_schema.views
where table_schema = 'public' and table_name in ('salesdetail_amounts', 'sales_totals');       -- 2 rows

select routine_name from information_schema.routines
where routine_schema = 'public' and routine_name = 'sales_total_amount';                      -- 1 row

-- 2. Confirm PostgREST public roles (anon, authenticated) have zero privileges
select grantee, table_name, privilege_type
from information_schema.role_table_grants
where table_schema = 'public'
  and table_name in ('salesdetail_amounts', 'sales_totals')
  and grantee in ('anon', 'authenticated');                                                   -- 0 rows

```

#### Step 3: Verify against sample data (read-only)

Both totals below come from the HOPE sample dataset:

```sql
-- Single transaction check (TR000001 -> 3284.70)
select transno, salesdate, custno, custname, salesperson_name, line_count, total_amount,
       public.sales_total_amount(transno) as fn_check
from public.sales_totals
where transno = 'TR000001';

-- Grand total across all active sample sales (expected: 688935.47)
select round(sum(total_amount), 2) as grand_total
from public.sales_totals;

```

#### Step 4: Edge-case test (rolls back automatically, nothing saved)

Run as a single block in the SQL Editor to prove historical price resolution, soft-deleted line exclusion, and zero-line header handling:

```sql
do $$
declare
    v_cust     text;
    v_emp      text;
    v_before   numeric;
    v_after    numeric;
    v_deleted  numeric;
    v_lines    int;
begin
    select custno into v_cust from customer where not is_deleted order by custno limit 1;
    select empno  into v_emp  from employee where not is_deleted order by empno  limit 1;

    -- Throwaway product with two price effective dates
    insert into product (prodcode, description, unit) values ('ZS0001', 'Sales Total Test', 'pc');
    insert into pricehist (effdate, prodcode, unitprice) values
        ('2026-01-01', 'ZS0001', 100.00),
        ('2026-06-01', 'ZS0001', 150.00);

    -- Sale 1: dated before the June price increase (qty 2 @ 100.00 = 200.00)
    insert into sales (transno, salesdate, custno, empno) values ('ZT000001', '2026-03-15', v_cust, v_emp);
    insert into salesdetail (transno, prodcode, quantity) values ('ZT000001', 'ZS0001', 2);
    select total_amount into v_before from public.sales_totals where transno = 'ZT000001';

    -- Sale 2: dated after the June price increase (qty 2 @ 150.00 = 300.00)
    insert into sales (transno, salesdate, custno, empno) values ('ZT000002', '2026-07-01', v_cust, v_emp);
    insert into salesdetail (transno, prodcode, quantity) values ('ZT000002', 'ZS0001', 2);
    select total_amount into v_after from public.sales_totals where transno = 'ZT000002';

    -- Soft-delete the line item on Sale 2 -> total_amount must drop to 0.00 and line_count to 0
    update salesdetail set is_deleted = true where transno = 'ZT000002' and prodcode = 'ZS0001';
    select total_amount, line_count into v_deleted, v_lines from public.sales_totals where transno = 'ZT000002';

    raise exception 'TEST RESULT (rolled back, nothing saved): march_total=% | july_total=% | after_line_delete_total=% (lines=%)',
        v_before, v_after, v_deleted, v_lines;
end;
$$;

```

**Expected message:** `march_total=200.00 | july_total=300.00 | after_line_delete_total=0.00 (lines=0)`. (The SQL Editor displays `raise exception` as an error—this is intentional so the transaction rolls back cleanly.)

---

### 2. For Developers: How to use these views in Python/Flask

Always query `sales_totals` and `salesdetail_amounts` through the server's `DATABASE_URL` connection (`app/db.py`). Do **not** recalculate `quantity * unitprice` in Python or Jinja templates, or rounding and price-as-of logic may drift across screens.

#### A. Sales list screen (`S4-DEV-01`)

```python
# Active sales list with search (User role, or Active tab for Admin/Superadmin)
sql = """
    SELECT transno, salesdate, custno, custname, payterm,
           empno, salesperson_name, line_count, total_quantity, total_amount
      FROM public.sales_totals
     WHERE (%s = '' OR transno ILIKE %s OR custname ILIKE %s OR salesperson_name ILIKE %s)
     ORDER BY salesdate DESC, transno DESC
"""

```

* **Admin / Superadmin "Inactive" or "All" tabs (`S4-DEV-07`):** Because `sales_totals` filters `WHERE NOT s.is_deleted`, query the base `sales` table joined to `customer` and `employee` when displaying soft-deleted sales headers on the Inactive/All tabs.

#### B. Sale Details screen (`S4-DEV-02`)

```python
# Line items for a single transaction
sql = """
    SELECT transno, prodcode, product_description, unit,
           quantity, unitprice, line_amount
      FROM public.salesdetail_amounts
     WHERE transno = %s
     ORDER BY prodcode
"""

```

* **Auto-filling unit price on Add/Edit line item:** When a user selects a product on the Sale Detail modal, fetch its price as of the header's `salesdate`:
```python
sql = "SELECT public.price_as_of(%s, %s) AS unitprice"

```


If `unitprice` is `None`, show a dash (`—`) and block saving the line item until a valid price exists on or before `salesdate`.

#### C. Payments & Reports (`S4-DEV-03`, `S4-DEV-05`, `S4-DEV-06`)

* **Remaining balance (`S4-DBA-02` / `S4-DEV-06`):** Compare `sales_totals.total_amount` against `COALESCE(SUM(payment.amount), 0)` where `NOT payment.is_deleted`.
* **Top Customers / Top Products / Top Sales (`S4-DEV-05`):** Aggregate directly from `sales_totals` and `salesdetail_amounts` filtered by `salesdate BETWEEN %s AND %s`.

#### Rules for Developers

* **Never store `unitprice` in `salesdetail`:** The table intentionally has no `unitprice` column. Always let `price_as_of(prodcode, salesdate)` and `salesdetail_amounts` compute it.
* **Wrap all writes in `withUser(...)`:** Every `INSERT` or `UPDATE` on `sales` or `salesdetail` must set `app.username` in the transaction so `stamp` and `audit_log` record the logged-in user (`S1-DBA-06`).
* **Enforce permissions server-side:** Check `sales.detailView`, `sales.detailAdd`, `sales.detailEdit`, `sales.detailDelete`, and `sales.delete` in Flask routes—not just by hiding buttons in templates.

---

### 3. For Testers: Verification & Acceptance Checklist

Use this checklist when executing **S4-TST-01** (*sales transaction and price-as-of-date*) and **S4-TST-02** (*payment and balance tests*):

| Test Case | Steps to Execute | Expected Result |
| --- | --- | --- |
| **TC-01: Header total matches sum of lines** | Open an existing sale (e.g., `TR000001`) and compare the header total on the Sales list against the sum of all line amounts in Sale Details. | `TR000001` shows `total_amount = 3,284.70`, matching the exact sum of its line items. |
| **TC-02: Historical price lock-in** | Create or view a sale dated **before** a product's latest price change (e.g., using `DM0001`, which is `13.75` before `2027-01-01` and `14.50` on/after `2027-01-01`). | The line item uses the price effective on `salesdate` (`13.75`), **not** a future or newer price. |
| **TC-03: Changing sale date updates price lookup** | Edit a sale header's `salesdate` across a product's price effective boundary and reload Sale Details. | `unitprice` and `line_amount` update to match `price_as_of(prodcode, new_salesdate)`. |
| **TC-04: Soft-deleting a line item** | Soft-delete one line item (`salesdetail.is_deleted = true`) on a multi-line sale. | The deleted line disappears from active details; `line_count` decreases by 1 and `total_amount` decreases by that line's `line_amount`. |
| **TC-05: Empty sale header (0 lines)** | Create a new sale header with no line items yet (or soft-delete all of its lines). | The sale still appears in the active Sales list with `line_count = 0` and `total_amount = 0.00`. |
| **TC-06: Soft-deleted sale header** | Soft-delete an active sale header (after deleting its child lines/payments per `S4-DBA-05`). | The sale disappears from the User role's active list (`sales_totals`), and appears only on the Admin/Superadmin Inactive/All tabs. |
| **TC-07: Product with no price on sale date** | Attempt to add a product with no `pricehist` row on or before `salesdate` (e.g., `DM0006`). | Unit price displays as `—` (`NULL`) and does not crash the page with a `NoneType` multiplication error. |

---

### Common errors (S4-DBA-01)

| Error says | Cause |
| --- | --- |
| `function price_as_of(character varying, date) does not exist` | `S2-DBA-02` (`20261104000200_price_as_of.sql`) is not applied yet. Run `python db/migrate.py`. |
| `permission denied for view sales_totals` (or `salesdetail_amounts`) | The request came through Supabase's public PostgREST API (`anon`/`authenticated`). Query via the Flask server's `DATABASE_URL` pool instead. |
| `line_amount` shows `0.00` for a newly added product | That product has no active `pricehist` row with `effdate <= salesdate`. Add an effective price in Product Price History first. |
| Header `total_amount` does not change after deleting a line | The app deleted from a local cached variable instead of re-querying `sales_totals`, or `salesdetail.is_deleted` was not set to `true`. |

### Rules (S4-DBA-01)

* **Never edit a merged migration.** Fix any future view or rounding adjustments with a new timestamped migration file.
* **Keep calculations in the database.** `salesdetail_amounts` and `sales_totals` are the single source of truth for line amounts and transaction totals across the Sales, Payments, and Reports modules.

## END OF ADDENDUM S4-DBA-01


---

## ADDENDUM S4-DBA-02: Payment balance view

**Task:** Payment balance view (`S4-DBA-02`).
**Migration file:** `supabase/migrations/20261113000100_payment_balance_view.sql`
**For:** the **DB Admin** (apply, verify, and lock down), **Developers** (building Record Payment in `S4-DEV-03` and Balance Views in `S4-DEV-06`), and **Testers** (executing payment and balance tests in `S4-TST-02`).

---

### Before you start

- `S4-DBA-01` (`20261112000100_sales_totals_and_line_amounts.sql`) must be applied first because `sales_balances` builds on `public.sales_totals`.
- Check migration status:
  ```bash
  python db/migrate.py status
  ```
  `20261113000100_payment_balance_view.sql` must show as `applied`. If it shows `PENDING`, run `python db/migrate.py`.

---

### What it adds

| Object | Type | What it does |
|---|---|---|
| `sales_balances` | View | Active sales transactions with `total_amount`, `payment_count`, `amount_paid`, `balance` (`total_amount - amount_paid`), `last_paydate`, and `payment_status`. |
| `customer_balances` | View | Active customers with aggregated `transaction_count`, `total_sales`, `total_paid`, `total_balance`, and `unpaid_or_partial_count`. |
| `sales_balance_amount(transno)` | Function | Returns the remaining active balance (`numeric(12,2)`) for a single transaction number. |
| `payment_transno_ix` | Partial Index | Indexes `payment(transno) WHERE NOT is_deleted` to speed up per-transaction payment sums and delete-rule checks (`S4-DBA-05`). |

### The balance & status rules

| Condition | `balance` | `payment_status` |
|---|---|---|
| `total_amount = 0` and `amount_paid = 0` | `0.00` | `No Lines` |
| `amount_paid = 0` and `total_amount > 0` | `total_amount` | `Unpaid` |
| `0 < amount_paid < total_amount` | `total_amount - amount_paid` | `Partial` |
| `amount_paid >= total_amount` (and `total_amount > 0`) | `0.00` (or negative if overpaid) | `Paid` |
| Soft-deleted payment (`payment.is_deleted = true`) | Excluded from `amount_paid` and `payment_count` | Recalculates automatically |
| Soft-deleted sale (`sales.is_deleted = true`) | Excluded from `sales_balances` and `customer_balances` | Excluded |

---

### 1. For the DB Admin: Apply, check, and verify

#### Step 1: Apply the migration
```bash
python db/migrate.py
```

#### Step 2: Check objects, index, and API lockdown (SQL Editor, read-only)
```sql
-- 1. Confirm both views, function, and index exist
select table_name from information_schema.views
where table_schema = 'public' and table_name in ('sales_balances', 'customer_balances');         -- 2 rows

select routine_name from information_schema.routines
where routine_schema = 'public' and routine_name = 'sales_balance_amount';                        -- 1 row

select indexname from pg_indexes
where schemaname = 'public' and indexname = 'payment_transno_ix';                                 -- 1 row

-- 2. Confirm PostgREST public roles (anon, authenticated) have zero privileges
select grantee, table_name, privilege_type
from information_schema.role_table_grants
where table_schema = 'public'
  and table_name in ('sales_balances', 'customer_balances')
  and grantee in ('anon', 'authenticated');                                                       -- 0 rows
```

#### Step 3: Verify against sample data (read-only)
```sql
-- Check sample transaction balances and statuses
select payment_status, count(*) as tx_count, sum(total_amount) as sales_sum, sum(amount_paid) as paid_sum, sum(balance) as balance_sum
from public.sales_balances
group by payment_status
order by payment_status;

-- Check top customer balances
select custno, custname, transaction_count, total_sales, total_paid, total_balance, unpaid_or_partial_count
from public.customer_balances
where transaction_count > 0
order by total_balance desc, custno
limit 10;
```

#### Step 4: Edge-case test (rolls back automatically, nothing saved)
Run as a single block in the SQL Editor to verify `Unpaid -> Partial -> Paid` transitions and soft-deleted payment reversal:
```sql
do $$
declare
    v_cust   text;
    v_emp    text;
    v_s1     text;  v_b1 numeric;
    v_s2     text;  v_b2 numeric;
    v_s3     text;  v_b3 numeric;
    v_s4     text;  v_b4 numeric;
begin
    select custno into v_cust from customer where not is_deleted order by custno limit 1;
    select empno  into v_emp  from employee where not is_deleted order by empno  limit 1;

    insert into product (prodcode, description, unit) values ('ZP9001', 'Balance Test Item', 'pc');
    insert into pricehist (effdate, prodcode, unitprice) values ('2026-01-01', 'ZP9001', 500.00);

    -- Sale for 1,000.00 (qty 2 @ 500.00)
    insert into sales (transno, salesdate, custno, empno) values ('ZB000001', '2026-05-01', v_cust, v_emp);
    insert into salesdetail (transno, prodcode, quantity) values ('ZB000001', 'ZP9001', 2);

    -- 1. Before any payment -> Unpaid, balance = 1000.00
    select payment_status, balance into v_s1, v_b1 from public.sales_balances where transno = 'ZB000001';

    -- 2. First payment of 400.00 -> Partial, balance = 600.00
    insert into payment (orno, paydate, amount, transno) values ('OR900001', '2026-05-05', 400.00, 'ZB000001');
    select payment_status, balance into v_s2, v_b2 from public.sales_balances where transno = 'ZB000001';

    -- 3. Second payment of 600.00 -> Paid, balance = 0.00
    insert into payment (orno, paydate, amount, transno) values ('OR900002', '2026-05-10', 600.00, 'ZB000001');
    select payment_status, balance into v_s3, v_b3 from public.sales_balances where transno = 'ZB000001';

    -- 4. Soft-delete second payment -> reverts to Partial, balance = 600.00
    update payment set is_deleted = true where orno = 'OR900002';
    select payment_status, balance into v_s4, v_b4 from public.sales_balances where transno = 'ZB000001';

    raise exception 'TEST RESULT (rolled back, nothing saved): unpaid=% (%) | partial=% (%) | paid=% (%) | after_delete=% (%)',
        v_s1, v_b1, v_s2, v_b2, v_s3, v_b3, v_s4, v_b4;
end;
$$;
```
**Expected message:** `unpaid=Unpaid (1000.00) | partial=Partial (600.00) | paid=Paid (0.00) | after_delete=Partial (600.00)`. (The SQL Editor displays `raise exception` as an error—this is intentional so the transaction rolls back cleanly.)

---

### 2. For Developers: How to use these views in Python/Flask

#### A. Per-transaction balance view (`S4-DEV-06` & `S4-DEV-03`)
```python
sql = """
    SELECT transno, salesdate, custno, custname, payterm,
           salesperson_name, line_count, total_amount,
           payment_count, amount_paid, balance, last_paydate, payment_status
      FROM public.sales_balances
     WHERE (%s = '' OR transno ILIKE %s OR custname ILIKE %s)
       AND (%s = 'ALL' OR payment_status = %s)
     ORDER BY salesdate DESC, transno DESC
"""
```

#### B. Per-customer balance view (`S4-DEV-06`)
```python
sql = """
    SELECT custno, custname, address, payterm,
           transaction_count, total_sales, total_paid, total_balance, unpaid_or_partial_count
      FROM public.customer_balances
     WHERE (%s = '' OR custno ILIKE %s OR custname ILIKE %s)
     ORDER BY total_balance DESC, custname ASC
"""
```

#### C. Recording a payment (`S4-DEV-03`)
1. Before inserting into `payment`, check the transaction's current balance using `SELECT public.sales_balance_amount(%s)` (or read `balance` from `sales_balances`).
2. Validate in Python that `amount > 0` and (unless overpayments are allowed by business rules) `amount <= balance`.
3. Wrap the `INSERT INTO payment (orno, paydate, amount, transno) ...` in `withUser(...)` so `stamp` and `audit_log` record the logged-in user.

---

### 3. For Testers: Verification & Acceptance Checklist

Use this checklist when executing **S4-TST-02** (*Payment and balance tests*):

| Test Case | Steps to Execute | Expected Result |
|---|---|---|
| **TC-01: New sale starts Unpaid** | Create a sale with line items totaling `1,000.00` and no payments. | `sales_balances` shows `amount_paid = 0.00`, `balance = 1,000.00`, and `payment_status = 'Unpaid'`. |
| **TC-02: Partial payment updates balance** | Record a payment of `400.00` against that transaction. | `amount_paid = 400.00`, `balance = 600.00`, `payment_count = 1`, and `payment_status = 'Partial'`. |
| **TC-03: Final payment marks Paid** | Record a second payment of `600.00` against the same transaction. | `amount_paid = 1,000.00`, `balance = 0.00`, `payment_count = 2`, and `payment_status = 'Paid'`. |
| **TC-04: Customer balance aggregation** | Open the Customer Balance view for a customer with multiple transactions (some Paid, some Partial/Unpaid). | `total_sales`, `total_paid`, and `total_balance` equal the exact sums across all of that customer's active transactions. |
| **TC-05: Soft-deleting a payment** | Soft-delete an active payment (`payment.is_deleted = true`). | `amount_paid` decreases by the deleted payment's amount, `balance` increases accordingly, and `payment_status` updates (`Paid` -> `Partial` or `Unpaid`). |
| **TC-06: Editing sale lines recalculates balance** | Add or remove a line item on a `Partial` or `Paid` sale. | `total_amount` and `balance` recalculate automatically (`new_total_amount - amount_paid`). |

---

### Common errors (S4-DBA-02)

| Error says | Cause |
|---|---|
| `relation "public.sales_totals" does not exist` | `S4-DBA-01` (`20261112000100_sales_totals_and_line_amounts.sql`) is not applied yet. Apply it first. |
| `duplicate key value violates unique constraint "payment_pkey"` | The Official Receipt number (`orno`) already exists (including soft-deleted payment rows). Ensure auto-numbering checks `payment` without filtering `is_deleted`. |
| `permission denied for view sales_balances` (or `customer_balances`) | The call came through Supabase's public PostgREST API. Always query via the Flask server's `DATABASE_URL` pool. |

### Rules (S4-DBA-02)

- **Never edit a merged migration.** Fix any future status label or view changes with a new timestamped migration.
- **Do not store running balances in `sales` or `customer` tables.** Computing `balance` dynamically in `sales_balances` and `customer_balances` prevents desynchronization when line items or payments are edited or soft-deleted.

## END OF ADDENDUM S4-DBA-02


---

## ADDENDUM S4-DBA-03: Report queries (all 7 Reports module queries)

**Task:** Report queries: master list, active/all employees, employee job history, Top Customers/Products/Sales (date range, Top N) (`S4-DBA-03`).
**Migration file:** `supabase/migrations/20261114000100_report_queries_and_views.sql`
**For:** the **DB Admin** (apply, verify, and lock down), **Developers** (building Reports Part 1 & 2 in `S4-DEV-04` and `S4-DEV-05`), and **Testers** (testing all 7 reports, filters, and permissions in `S4-TST-03`).

---

### Before you start

- `S4-DBA-01` (`salesdetail_amounts`, `sales_totals`) and `S4-DBA-02` (`sales_balances`) must be applied first.
- Check migration status:
  ```bash
  python db/migrate.py status
  ```
  `20261114000100_report_queries_and_views.sql` must show as `applied`. If it shows `PENDING`, run `python db/migrate.py`.

---

### What it adds (mapped to the 7 permission codes)

| # | Report Name | Required Right (`permission`) | Database Object | Filter Parameters |
|---|---|---|---|---|
| 1 | Product Master List | `reports.productMaster` | `rpt_product_master` (View) | None (all active products) |
| 2 | Active Employees | `reports.activeEmployees` | `rpt_active_employees` (View) | None (`NOT is_deleted` and `sepdate IS NULL`) |
| 3 | All Employees | `reports.allEmployees` | `rpt_all_employees` (View) | None (`NOT is_deleted`, includes separated) |
| 4 | Employee Job History | `reports.empJobHistory` | `rpt_employee_job_history` (View) | Optional `empno` / `deptcode` filter in `WHERE` |
| 5 | Top Customers | `reports.topCustomers` | `rpt_top_customers(start_date, end_date, top_n)` | `p_start_date`, `p_end_date`, `p_top_n` |
| 6 | Top Products | `reports.topProducts` | `rpt_top_products(start_date, end_date, top_n)` | `p_start_date`, `p_end_date`, `p_top_n` |
| 7 | Top Sales | `reports.topSales` | `rpt_top_sales(start_date, end_date, top_n)` | `p_start_date`, `p_end_date`, `p_top_n` |

Also adds `sales_salesdate_ix` (`sales(salesdate DESC) WHERE NOT is_deleted`) so date-range queries stay fast as sales grow.

### Key business rules

| Rule | How the database enforces it |
|---|---|
| **Active Employees vs. All Employees** | `rpt_active_employees` filters `WHERE sepdate IS NULL` (excludes staff who resigned/separated, such as `00015` and `E0002`). `rpt_all_employees` includes them and labels `employment_status` as `'Active'` or `'Separated'`. Both exclude soft-deleted (`is_deleted = true`) employees. |
| **Historical pricing in Top Products / Customers / Sales** | Uses `salesdetail_amounts` and `sales_balances`, so revenue always reflects the unit price on `salesdate`, never today's price. |
| **Optional date bounds** | Passing `NULL` for `p_start_date` or `p_end_date` leaves that bound open (so passing `(NULL, NULL, 10)` returns all-time Top 10). |
| **Minimum Top N guard** | `GREATEST(COALESCE(p_top_n, 10), 1)` prevents invalid `0` or negative limits and defaults to `10` if omitted. |
| **Zero-amount exclusion in Top-N** | Customers, products, or empty draft sales with `0.00` total in the selected period are excluded from Top-N rankings. |

---

### 1. For the DB Admin: Apply, check, and verify

#### Step 1: Apply the migration
```bash
python db/migrate.py
```

#### Step 2: Check objects, index, and API lockdown (SQL Editor, read-only)
```sql
-- 1. Confirm all 4 report views exist
select table_name from information_schema.views
where table_schema = 'public'
  and table_name in ('rpt_product_master', 'rpt_active_employees', 'rpt_all_employees', 'rpt_employee_job_history')
order by table_name;                                                                              -- 4 rows

-- 2. Confirm all 3 Top-N report functions exist
select routine_name from information_schema.routines
where routine_schema = 'public'
  and routine_name in ('rpt_top_customers', 'rpt_top_products', 'rpt_top_sales')
order by routine_name;                                                                            -- 3 rows

-- 3. Confirm sales_salesdate_ix exists
select indexname from pg_indexes
where schemaname = 'public' and indexname = 'sales_salesdate_ix';                                 -- 1 row

-- 4. Confirm PostgREST public roles (anon, authenticated) have zero privileges
select grantee, table_name, privilege_type
from information_schema.role_table_grants
where table_schema = 'public'
  and table_name like 'rpt\_%'
  and grantee in ('anon', 'authenticated');                                                       -- 0 rows
```

#### Step 3: Smoke-test all 7 reports on sample/demo data (read-only)
```sql
-- Reports 1–4 row counts
select 'rpt_product_master' as report, count(*) as rows from public.rpt_product_master
union all
select 'rpt_active_employees', count(*) from public.rpt_active_employees
union all
select 'rpt_all_employees', count(*) from public.rpt_all_employees
union all
select 'rpt_employee_job_history', count(*) from public.rpt_employee_job_history;

-- Verify Active Employees < All Employees (separated employees excluded from Active)
select empno, full_name, employment_status, sepdate
from public.rpt_all_employees
where sepdate is not null;

-- Reports 5–7 (All-time Top 5 and 2011 date-range Top 5)
select * from public.rpt_top_customers(null, null, 5);
select * from public.rpt_top_products('2011-01-01', '2011-12-31', 5);
select * from public.rpt_top_sales('2011-01-01', '2011-12-31', 5);
```

---

### 2. For Developers: How to call each report in Python/Flask

Every report route **must check the user's corresponding `reports.*` permission** on the server before running the query (Superadmin bypasses per-action checks as usual).

#### Part 1 Reports (`S4-DEV-04`)
```python
# 1. Product Master List (requires 'reports.productMaster')
SELECT prodcode, description, unit, current_unitprice
  FROM public.rpt_product_master;

# 2. Active Employees (requires 'reports.activeEmployees')
SELECT empno, full_name, gender, birthdate, hiredate, jobcode, jobdesc, deptcode, deptname, job_since
  FROM public.rpt_active_employees;

# 3. All Employees (requires 'reports.allEmployees')
SELECT empno, full_name, gender, birthdate, hiredate, sepdate, employment_status, jobdesc, deptname
  FROM public.rpt_all_employees;

# 4. Employee Job History (requires 'reports.empJobHistory')
# Optional filter by employee (%s IS NULL OR empno = %s)
SELECT empno, full_name, effdate, jobcode, jobdesc, deptcode, deptname, salary
  FROM public.rpt_employee_job_history
 WHERE (%s IS NULL OR empno = %s);
```

#### Part 2 Reports (`S4-DEV-05`)
Pass `(start_date, end_date, top_n)` as bound parameters (`None` when a date input is left blank):
```python
# 5. Top Customers (requires 'reports.topCustomers')
SELECT rank_no, custno, custname, payterm, transaction_count, total_sales, total_paid, total_balance
  FROM public.rpt_top_customers(%s, %s, %s);

# 6. Top Products (requires 'reports.topProducts')
SELECT rank_no, prodcode, description, unit, order_count, total_quantity, total_revenue
  FROM public.rpt_top_products(%s, %s, %s);

# 7. Top Sales (requires 'reports.topSales')
SELECT rank_no, transno, salesdate, custno, custname, salesperson_name, line_count, total_amount, payment_status
  FROM public.rpt_top_sales(%s, %s, %s);
```

---

### 3. For Testers: Verification & Acceptance Checklist

Use this checklist when executing **S4-TST-03** (*Report tests: all seven reports — date range, Top N, per-report rights, Print / Save as PDF*):

| Test Case | Steps to Execute | Expected Result |
|---|---|---|
| **TC-01: Per-report permission gating** | Log in as a `user` granted only `reports.productMaster` (and denied the other 6 `reports.*` rights). Try opening the Reports menu and navigating directly to the other 6 report URLs. | Only Product Master List is accessible; direct requests to the other 6 reports return `403 Forbidden`. |
| **TC-02: Product Master List accuracy** | Run Product Master List and compare with the Product module. | Lists all active products (`is_deleted = false`), displays `—` where `current_unitprice` is `NULL` (e.g., `DM0006`), and excludes deleted products (`DM0004`). |
| **TC-03: Active vs. All Employees** | Run both employee reports side by side. | Separated employees (e.g., `00015`, `E0002`) appear in **All Employees** with status `Separated` and their `sepdate`, but are excluded from **Active Employees**. Deleted employees (`E0003`) appear in neither. |
| **TC-04: Employee Job History** | Run Employee Job History (all employees and filtered to a single employee). | Rows are ordered newest-effective-date first per employee, exclude soft-deleted job history rows (e.g., `E0008`'s `2026-10-01` row), and display formatted salaries. |
| **TC-05: Top N limit enforcement** | Run Top Customers, Top Products, and Top Sales with `Top N = 3`, `5`, and `10`. | Each report returns at most `N` rows ranked strictly in descending order of total sales / revenue / amount. |
| **TC-06: Date range filtering** | Run Top Customers, Top Products, and Top Sales with a narrow date range (e.g., `2011-01-01` to `2011-03-31`) vs. blank dates. | Only transactions whose `salesdate` falls inclusively within `[start_date, end_date]` are aggregated; transactions outside the range are excluded. |
| **TC-07: Soft-deleted sales/lines excluded** | Soft-delete a sale header or line item and re-run Top Customers, Top Products, and Top Sales. | Deleted sales and deleted line items immediately disappear from all three Top-N reports. |

---

### Common errors (S4-DBA-03)

| Error says | Cause |
|---|---|
| `relation "public.sales_balances" does not exist` | `S4-DBA-02` (`20261113000100_payment_balance_view.sql`) has not been applied yet. Apply `S4-DBA-01` and `S4-DBA-02` first. |
| `function public.rpt_top_customers(unknown, unknown, integer) is not unique` | Passing literal `NULL` without casting in raw SQL (`rpt_top_customers(null, null, 5)` works because only one overload exists; avoid creating overloaded signatures). |
| `permission denied for view rpt_product_master` (or function `rpt_top_*`) | Request came through Supabase's public PostgREST API. Always query through the Flask server's `DATABASE_URL` pool. |

### Rules (S4-DBA-03)

- **Never edit a merged migration.** Add a new timestamped migration if report columns or sort orders need adjustment.
- **Keep report aggregations in PostgreSQL.** Developers should call `rpt_*` views and functions directly rather than fetching raw tables and grouping in Python.

## END OF ADDENDUM S4-DBA-03


---

## ADDENDUM S4-DBA-04: Audit log query with filters

**Task:** Audit log query with filters (`S4-DBA-04`).
**Migration file:** `supabase/migrations/20261115000100_audit_log_query_and_indexes.sql`
**For:** the **DB Admin** (apply, verify, and lock down), **Developers** (building the Superadmin Audit Log Viewer in `S4-DEV-08`), and **Testers** (verifying audit log entries, filters, and access restrictions in `S4-TST-04` and `S4-TST-05`).

---

### Before you start

- `S1-DBA-02` (`audit_log`), `S1-DBA-06` (`audit_user()`), and `pg_trgm` extension (`extensions` schema) must be applied.
- Check migration status:
  ```bash
  python db/migrate.py status
  ```
  `20261115000100_audit_log_query_and_indexes.sql` must show as `applied`. If it shows `PENDING`, run `python db/migrate.py`.

---

### What it adds

| Object | Type | What it does |
|---|---|---|
| `audit_log_action_at_ix` | B-tree Index | Accelerates default reverse-chronological sorting (`action_at DESC, audit_id DESC`). |
| `audit_log_table_action_at_ix` | B-tree Index | Accelerates filtering by `table_name` sorted by newest first. |
| `audit_log_action_action_at_ix` | B-tree Index | Accelerates filtering by `action` (`ADD`, `EDIT`, `DELETE`, `RESTORE`). |
| `audit_log_action_by_trgm_ix` | GIN Trigram Index | Accelerates `ILIKE` search on `action_by` (email / actor). |
| `audit_log_record_key_trgm_ix` | GIN Trigram Index | Accelerates `ILIKE` search on `record_key` (e.g., `TR000001`, `C0001`, `00001`). |
| `audit_log_view` | View | Adds `action_at_manila` (formatted `Asia/Manila` timestamp) and `changed_fields` (`text[]` listing modified columns on `EDIT` rows, excluding `stamp`). |
| `search_audit_log(...)` | Function | Parameterized filter + pagination query supporting `table_name`, `action`, `action_by`, `search`, `start_date`, `end_date`, `limit`, and `offset`, plus `total_count` window column. |

### Filter & timezone rules

| Rule | Behavior |
|---|---|
| **Timezone alignment** | `p_start_date` and `p_end_date` are evaluated against `(action_at AT TIME ZONE 'Asia/Manila')::date` so date filters match the Philippine timestamps printed in `stamp` and `action_at_manila`. |
| **Optional parameters** | Passing `NULL` or `''` for any filter ignores that filter. Calling `search_audit_log()` with no arguments returns the newest 50 rows across all tables. |
| **Page size bounds** | `p_limit` is clamped between `1` and `500` (default `50`); `p_offset` is clamped to `>= 0`. |
| **Total count included** | Every returned row includes `total_count` (total matching rows before `LIMIT`/`OFFSET`) so the UI can render page numbers (`Page X of Y`) in a single query. |
| **Append-only protection** | `audit_log` remains strictly append-only (`trg_protect_audit_log` blocks `UPDATE`, `DELETE`, and `TRUNCATE`). |

---

### 1. For the DB Admin: Apply, check, and verify

#### Step 1: Apply the migration
```bash
python db/migrate.py
```

#### Step 2: Check indexes, view, function, and API lockdown (SQL Editor, read-only)
```sql
-- 1. Confirm all 5 audit_log indexes exist
select indexname from pg_indexes
where schemaname = 'public' and tablename = 'audit_log' and indexname like 'audit_log_%\_ix'
order by indexname;                                                                               -- 5 rows

-- 2. Confirm view and function exist
select table_name from information_schema.views
where table_schema = 'public' and table_name = 'audit_log_view';                                  -- 1 row

select routine_name from information_schema.routines
where routine_schema = 'public' and routine_name = 'search_audit_log';                            -- 1 row

-- 3. Confirm PostgREST public roles (anon, authenticated) have zero privileges
select grantee, table_name, privilege_type
from information_schema.role_table_grants
where table_schema = 'public'
  and table_name in ('audit_log', 'audit_log_view')
  and grantee in ('anon', 'authenticated');                                                       -- 0 rows
```

#### Step 3: Smoke-test filtered queries (read-only)
```sql
-- Latest 10 audit entries across all tables
select audit_id, action_at_manila, table_name, action, record_key, action_by, changed_fields, total_count
from public.search_audit_log(null, null, null, null, null, null, 10, 0);

-- Filter by table = 'customer' and action = 'EDIT'
select audit_id, action_at_manila, record_key, action_by, changed_fields, old_values, new_values
from public.search_audit_log('customer', 'EDIT', null, null, null, null, 20, 0);
```

---

### 2. For Developers: Using `search_audit_log` in the Audit Log Viewer (`S4-DEV-08`)

#### A. Access control rule
- **Superadmin only:** Check `session["user"]["role_code"] == "superadmin"` on every route and API endpoint serving the Audit Log Viewer. Return `403 Forbidden` for `admin` and `user` roles.

#### B. Calling `search_audit_log(...)` from Python/Flask
Escape `%` and `_` in free-text inputs (`action_by`, `search`) before passing them to SQL so literal underscores in emails or keys are matched accurately:

```python
def escape_like(value: str | None) -> str | None:
    if not value or not value.strip():
        return None
    return value.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

sql = """
    SELECT audit_id, table_name, action, record_key, action_by,
           action_at_manila, changed_fields, old_values, new_values, total_count
      FROM public.search_audit_log(%s, %s, %s, %s, %s, %s, %s, %s)
"""
params = (
    table_name or None,          # e.g. 'customer', 'sales', 'payment', or None
    action or None,              # 'ADD', 'EDIT', 'DELETE', 'RESTORE', or None
    escape_like(action_by),      # partial actor email/name or None
    escape_like(search),         # partial record_key / table / actor or None
    start_date or None,          # 'YYYY-MM-DD' or None
    end_date or None,            # 'YYYY-MM-DD' or None
    page_size,                   # e.g. 25 or 50
    (page - 1) * page_size,      # offset
)
```

#### C. Dropdown options for the UI filter bar
- **Action dropdown:** `ALL`, `ADD`, `EDIT`, `DELETE`, `RESTORE`
- **Table dropdown:** Can be populated dynamically with `SELECT DISTINCT table_name FROM public.audit_log ORDER BY table_name;` (or static list: `customer`, `product`, `pricehist`, `department`, `job`, `employee`, `jobhistory`, `sales`, `salesdetail`, `payment`).
- **Diff / Details modal:** Use `changed_fields` to highlight modified keys between `old_values` and `new_values` when `action = 'EDIT'`.

---

### 3. For Testers: Verification & Acceptance Checklist

Use this checklist when testing the Audit Log Viewer (`S4-DEV-08` / `S4-TST-04` / `S4-TST-05`):

| Test Case | Steps to Execute | Expected Result |
|---|---|---|
| **TC-01: Superadmin-only access** | Log in as `user` and `admin`, then attempt to view the sidebar link or navigate directly to the Audit Log URL. | Link is hidden; direct URL access returns `403 Forbidden`. Only `superadmin` can open it. |
| **TC-02: ADD / EDIT / DELETE / RESTORE capture** | Perform one Add, Edit, Soft Delete, and Restore on a record (e.g., a Customer or Sale) while signed in as a known user, then refresh the Audit Log Viewer. | Four entries appear with matching `table_name`, `action`, `record_key`, `action_by` (logged-in user's email), and `changed_fields` populated on the `EDIT` row. |
| **TC-03: Filter by table & action** | Select `table_name = 'sales'` and `action = 'ADD'`. | Only `ADD` entries for `sales` are displayed, and pagination total updates to match. |
| **TC-04: Filter by actor & record key** | Search by a user's email in `action_by` and a transaction/customer code in `search`. | Matching rows return case-insensitively (`ILIKE`); underscores (`_`) in emails do not act as wildcards. |
| **TC-05: Date range filter (Manila time)** | Filter with `start_date` and `end_date` set to today's Philippine date. | Today's actions appear; actions outside the date range are excluded. |
| **TC-06: Pagination** | Navigate between Page 1 and Page 2 when `total_count > page_size`. | Rows advance without duplicates or skips, and `total_count` stays consistent across pages. |

---

### Common errors (S4-DBA-04)

| Error says | Cause |
|---|---|
| `operator class "gin_trgm_ops" does not exist` | `pg_trgm` extension is not enabled in the `extensions` schema (`20261026000100_enable_extensions.sql`). |
| `action_by` shows `postgres.xxxx` instead of a user's email | A Developer route wrote to a table without calling `withUser(...)` (`set_config('app.username', ..., true)`). |
| `audit_log is append-only.` | Someone attempted an `UPDATE` or `DELETE` on `audit_log`. This trigger protection is intentional. |

### Rules (S4-DBA-04)

- **Never edit a merged migration.** Fix any future filter or column changes with a new timestamped migration.
- **Never attach `trg_audit_log` to `app_user` or `password_reset_token` without stripping `password_hash` and `token_hash`** from `to_jsonb(OLD)` / `to_jsonb(NEW)`.

## END OF ADDENDUM S4-DBA-04


---

## ADDENDUM S4-DBA-05: Verify delete rules for sales with details or payments

**Task:** Verify delete rules for sales with details or payments (`S4-DBA-05`).
**Migration file:** `supabase/migrations/20261116000100_sales_delete_check_detail.sql`
**For:** the **DB Admin** (apply and run verification suite), **Developers** (building Sales soft delete and restore in `S4-DEV-07`), and **Testers** (testing delete guards and restore flows in `S4-TST-01`, `S4-TST-02`, and `S4-TST-05`).

---

### Before you start

- `S1-DBA-02`, `S2-DBA-04`, `S3-DBA-04`, and `S4-DBA-02` (`payment_transno_ix`) must be applied.
- Check migration status:
  ```bash
  python db/migrate.py status
  ```
  `20261116000100_sales_delete_check_detail.sql` must show as `applied`. If it shows `PENDING`, run `python db/migrate.py`.

---

### The rules

A sale header, sale line, or payment is "deleted" by setting `is_deleted = true`. Hard deletes (`DELETE` and `TRUNCATE`) are blocked on all three tables (`sales`, `salesdetail`, `payment`):

| Table | Refused while it has active | Allowed when |
|---|---|---|
| `sales` | `salesdetail` rows **or** `payment` rows | It has 0 active sale lines and 0 active payments (either never added, or all soft-deleted first). |
| `salesdetail` | *(leaf child table)* | Always allowed to soft-delete (provided the user has `sales.detailDelete`). |
| `payment` | *(leaf child table)* | Always allowed to soft-delete (subject to app-level payment rights). |

Restoring (`is_deleted = false`) is never blocked by the trigger.

### What this task changes

In `S2-DBA-04` and `S3-DBA-04`, `trg_check_children()` was upgraded to return error code `23503`, constraint `has_active_children`, and a human-readable `DETAIL` string for `customer`, `product`, `employee`, `department`, and `job`—but the `WHEN 'sales'` branch had been left with an empty `DETAIL`. This migration populates `DETAIL` for `sales`:

```text
Cannot delete sales row: 3 active related record(s) still exist.
DETAIL: 2 active sale line(s) and 1 active payment(s) still exist for this sale.
```

---

### 1. For the DB Admin: Apply, check, and verify

#### Step 1: Apply the migration
```bash
python db/migrate.py
```

#### Step 2: Check foreign keys and triggers on `sales`, `salesdetail`, and `payment` (read-only)
```sql
-- 1. Confirm every table with a foreign key pointing to sales is checked by trg_check_children()
select conrelid::regclass as child_table, conname as foreign_key, confrelid::regclass as parent_table
from pg_constraint
where contype = 'f' and confrelid = 'sales'::regclass
order by child_table::text;                                                                       -- 2 rows: payment, salesdetail

-- 2. Confirm all triggers on sales, salesdetail, and payment are active
select event_object_table as table_name, trigger_name, event_manipulation, action_timing
from information_schema.triggers
where event_object_schema = 'public'
  and event_object_table in ('sales', 'salesdetail', 'payment')
order by event_object_table, trigger_name;                                                        -- 13 rows total
```

#### Step 3: Run the 9-case verification block (rolls back automatically, nothing saved)
Run as a single block in the SQL Editor to test every delete, cascade-order, restore, and hard-delete scenario:
```sql
do $$
declare
    result  text := '';
    v_c     text;
    v_d     text;
    v_cust  text;
    v_emp   text;
    v_prod  text;
begin
    select custno   into v_cust from customer where not is_deleted order by custno   limit 1;
    select empno    into v_emp  from employee where not is_deleted order by empno    limit 1;
    select prodcode into v_prod from product  where not is_deleted order by prodcode limit 1;

    -- Setup throwaway sale ZS900001 with 1 line item and 1 payment
    insert into sales (transno, salesdate, custno, empno) values ('ZS900001', current_date, v_cust, v_emp);
    insert into salesdetail (transno, prodcode, quantity) values ('ZS900001', v_prod, 1);
    insert into payment (orno, paydate, amount, transno) values ('OR990001', current_date, 10.00, 'ZS900001');

    -- 1. Sale with BOTH active line item and active payment -> refused
    begin
        update sales set is_deleted = true where transno = 'ZS900001';
        result := result || E'\n1  sale with line + payment: DELETED (wrong)';
    exception when foreign_key_violation then
        get stacked diagnostics v_c = constraint_name, v_d = pg_exception_detail;
        result := result || E'\n1  sale with line + payment: refused [' || v_c || '] ' || v_d;
    end;

    -- 2. Soft-delete the line item only; active payment still blocks -> refused
    update salesdetail set is_deleted = true where transno = 'ZS900001' and prodcode = v_prod;
    begin
        update sales set is_deleted = true where transno = 'ZS900001';
        result := result || E'\n2  sale with payment only: DELETED (wrong)';
    exception when foreign_key_violation then
        get stacked diagnostics v_c = constraint_name, v_d = pg_exception_detail;
        result := result || E'\n2  sale with payment only: refused [' || v_c || '] ' || v_d;
    end;

    -- 3. Soft-delete the payment too; now 0 active children -> allowed
    update payment set is_deleted = true where orno = 'OR990001';
    begin
        update sales set is_deleted = true where transno = 'ZS900001';
        result := result || E'\n3  sale after all lines & payments deleted: deleted (ok)';
    exception when others then
        result := result || E'\n3  sale after all lines & payments deleted: refused (wrong) [' || SQLSTATE || '] ' || SQLERRM;
    end;

    -- 4. Restore the deleted sale -> allowed
    begin
        update sales set is_deleted = false where transno = 'ZS900001';
        result := result || E'\n4  restore deleted sale: restored (ok)';
    exception when others then
        result := result || E'\n4  restore deleted sale: refused (wrong) [' || SQLSTATE || '] ' || SQLERRM;
    end;

    -- 5. Sale with active line item only (no payments) -> refused
    update salesdetail set is_deleted = false where transno = 'ZS900001' and prodcode = v_prod;
    begin
        update sales set is_deleted = true where transno = 'ZS900001';
        result := result || E'\n5  sale with line only: DELETED (wrong)';
    exception when foreign_key_violation then
        get stacked diagnostics v_c = constraint_name, v_d = pg_exception_detail;
        result := result || E'\n5  sale with line only: refused [' || v_c || '] ' || v_d;
    end;

    -- 6. Brand-new empty sale (never had lines or payments) -> allowed
    insert into sales (transno, salesdate, custno, empno) values ('ZS900002', current_date, v_cust, v_emp);
    begin
        update sales set is_deleted = true where transno = 'ZS900002';
        result := result || E'\n6  empty sale with no children: deleted (ok)';
    exception when others then
        result := result || E'\n6  empty sale with no children: refused (wrong) [' || SQLSTATE || '] ' || SQLERRM;
    end;

    -- 7, 8, 9. Hard DELETE refused on sales, salesdetail, and payment
    begin
        delete from sales where transno = 'ZS900002';
        result := result || E'\n7  hard delete sales: ALLOWED (wrong)';
    exception when others then
        result := result || E'\n7  hard delete sales: refused [' || SQLSTATE || ']';
    end;

    begin
        delete from salesdetail where transno = 'ZS900001';
        result := result || E'\n8  hard delete salesdetail: ALLOWED (wrong)';
    exception when others then
        result := result || E'\n8  hard delete salesdetail: refused [' || SQLSTATE || ']';
    end;

    begin
        delete from payment where orno = 'OR990001';
        result := result || E'\n9  hard delete payment: ALLOWED (wrong)';
    exception when others then
        result := result || E'\n9  hard delete payment: refused [' || SQLSTATE || ']';
    end;

    raise exception E'TEST RESULT (rolled back, nothing saved):%', result;
end;
$$;
```

**Expected** (the SQL Editor shows it as an error, which is intended):

| Line | Expected |
|---|---|
| 1 | `refused [has_active_children] 1 active sale line(s) and 1 active payment(s) still exist for this sale.` |
| 2 | `refused [has_active_children] 0 active sale line(s) and 1 active payment(s) still exist for this sale.` |
| 3 | `deleted (ok)` |
| 4 | `restored (ok)` |
| 5 | `refused [has_active_children] 1 active sale line(s) and 0 active payment(s) still exist for this sale.` |
| 6 | `deleted (ok)` |
| 7–9 | `refused [P0001]` |

---

### 2. For Developers: Handling Sale Delete & Restore in Python/Flask (`S4-DEV-07`)

#### A. Catching `has_active_children` when deleting a sale
Match the exact `23503` + `has_active_children` handling used for Customers (`S2-DBA-04`) and Employees (`S3-DBA-04`):

```python
import psycopg2

try:
    with with_user(conn, current_user_email) as cur:
        cur.execute(
            "UPDATE public.sales SET is_deleted = TRUE WHERE transno = %s",
            (transno,),
        )
except psycopg2.Error as e:
    if e.pgcode == "23503" and e.diag.constraint_name == "has_active_children":
        return jsonify({
            "ok": False,
            "message": "This sale cannot be deleted yet.",
            "detail": e.diag.message_detail,
        }), 409
    raise
```

#### B. Important UI & Workflow Rules for `S4-DEV-07`
- **No silent cascade:** Soft-deleting a sale header does **not** automatically soft-delete its `salesdetail` lines or `payment` rows. Users must soft-delete active line items and payments first before the sale header can be soft-deleted.
- **Restoring a sale header does NOT automatically restore its old lines or payments:** When an Admin/Superadmin restores a soft-deleted sale (`SET is_deleted = FALSE`), remind them (or show in the UI) that previously soft-deleted line items or payments remain soft-deleted unless restored individually.
- **Permission checks:** Enforce `sales.delete` on the server for soft-deleting/restoring headers, and `sales.detailDelete` for soft-deleting/restoring line items.
- **Stamp & Audit trail:** Because `sales_biu_stamp` and `sales_aiu_audit` fire on `UPDATE`, setting `is_deleted = TRUE` automatically sets `stamp = 'DELETE <user> <manila_time>'` and logs `action = 'DELETE'` in `audit_log`; setting `is_deleted = FALSE` sets `stamp = 'RESTORE <user> <manila_time>'` and logs `action = 'RESTORE'`.

---

### 3. For Testers: Verification & Acceptance Checklist

Use this checklist when testing Sales soft delete and restore (`S4-DEV-07` / `S4-TST-01` / `S4-TST-02` / `S4-TST-05`):

| Test Case | Steps to Execute | Expected Result |
|---|---|---|
| **TC-01: Delete blocked by active line items** | Attempt to delete a sale that has 1+ active line items and 0 payments. | Delete is refused (`409 Conflict`) with message showing `N active sale line(s) and 0 active payment(s) still exist for this sale.` |
| **TC-02: Delete blocked by active payments** | Delete all line items on a sale that still has an active payment, then attempt to delete the sale header. | Delete is refused (`409 Conflict`) with message showing `0 active sale line(s) and N active payment(s) still exist for this sale.` |
| **TC-03: Delete succeeds once children are deleted** | Soft-delete all active line items and payments on a sale, then click Delete on the sale header. | Sale is soft-deleted (`is_deleted = true`), stamp reads `DELETE <user> <timestamp>`, and it moves to the Inactive tab. |
| **TC-04: Delete empty draft sale** | Create a new sale header with 0 line items and 0 payments, then delete it immediately. | Delete succeeds immediately without error. |
| **TC-05: Restore deleted sale** | On the Admin/Superadmin Inactive tab, click Restore on a soft-deleted sale. | Sale returns to the Active list (`sales_totals`), stamp reads `RESTORE <user> <timestamp>`, and `audit_log` records a `RESTORE` entry. |
| **TC-06: Permission enforcement** | Log in as a `user` without `sales.delete` (or without `sales.detailDelete`) and attempt to delete a sale or line item. | Delete buttons are hidden and direct POST/DELETE requests return `403 Forbidden`. |

---

### Common errors (S4-DBA-05)

| Error says | Cause |
|---|---|
| `Cannot delete sales row: N active related record(s) still exist.` with empty `DETAIL` | `20261116000100_sales_delete_check_detail.sql` has not been applied yet. Run `python db/migrate.py`. |
| `Hard delete/truncate not allowed on sales.` (code `P0001`) | Code executed `DELETE FROM sales ...` instead of `UPDATE sales SET is_deleted = true ...`. |
| `duplicate key value violates unique constraint "salesdetail_pkey"` when re-adding a deleted product to a sale | Soft-deleted line items still hold `(transno, prodcode)`. Update `is_deleted = false` (restore) and update `quantity` instead of inserting a duplicate key. |

### Rules (S4-DBA-05)

- **Never edit a merged migration.** Fix any future trigger changes with a new timestamped migration.
- **Always surface `e.diag.message_detail` in the UI** so users know whether line items, payments, or both must be removed first.

## END OF ADDENDUM S4-DBA-05


---

## ADDENDUM S4-DBA-06: Final DB review: rebuild from migrations, backup, docs

**Task:** Final DB review: rebuild from migrations, backup, docs (`S4-DBA-06`).
**Migration file:** None (operational verification, backup drill, and documentation sign-off).
**For:** the **DB Admin** (executing release readiness checks), **Developers** (final database object inventory), and **Testers** (confirming clean-state baseline before `S4-TST-05` full regression and `S4-TST-06` sign-off).

---

### Before you start

- All 27 migration files in `supabase/migrations/` (`S1-DBA-01` through `S4-DBA-05`) are merged and applied on the primary team database.
- `RESTORE_DATABASE_URL` in your `.env` points to your **secondary scratch Supabase project** (never the primary team database)[cite: 4].
- PostgreSQL client tools (`pg_dump` and `pg_restore`, version >= database version) are installed and on `PATH`[cite: 4].

---

### 1. Clean-Slate Migration Rebuild Drill (Secondary Project Only)

This drill proves that any developer, tester, or grading evaluator can take an empty PostgreSQL/Supabase instance and rebuild the entire HOPE database cleanly from `supabase/migrations/` using only `python db/migrate.py`[cite: 4].

#### Step 1: Safety check — confirm `RESTORE_DATABASE_URL` is NOT the primary project
Double-check `.env` so `DATABASE_URL` and `RESTORE_DATABASE_URL` have **different Supabase project refs**[cite: 4].

#### Step 2: Reset the secondary scratch database (`RESTORE_DATABASE_URL`)
In the **secondary project's** Supabase SQL Editor, wipe `public` and `supabase_migrations`:
```sql
-- RUN ONLY ON THE SECONDARY SCRATCH DATABASE (RESTORE_DATABASE_URL)
DROP SCHEMA IF EXISTS public CASCADE;
DROP SCHEMA IF EXISTS supabase_migrations CASCADE;
CREATE SCHEMA public;
GRANT ALL ON SCHEMA public TO postgres;
GRANT ALL ON SCHEMA public TO public;
```

#### Step 3: Run all 27 migrations from scratch against the secondary database
Temporarily point `DATABASE_URL` (or pass it inline in your terminal without saving to Git) to the secondary database and run `migrate.py`:
```bash
# PowerShell example (session-only environment override)
$env:DATABASE_URL = $env:RESTORE_DATABASE_URL
python db/migrate.py status   # Expected: 27 PENDING
python db/migrate.py          # Expected: all 27 applied cleanly in order
python db/migrate.py status   # Expected: 27 applied, 0 PENDING
```
*(Close that terminal afterward or reset `$env:DATABASE_URL` so your shell returns to `.env`'s primary `DATABASE_URL`.)*

---

### 2. Full Schema, Security, Trigger & Data Audit Query

Run this single read-only verification block in the SQL Editor (on **both** the primary database and the rebuilt secondary database) to confirm zero drift:

```sql
-- 1. Migration count (expected: 27)
SELECT count(*) AS applied_migrations FROM supabase_migrations.schema_migrations;

-- 2. Base tables with Row-Level Security enabled (expected: 17 tables, all rls_enabled = true)
SELECT count(*) AS total_tables,
       count(*) FILTER (WHERE rowsecurity) AS rls_enabled_tables
FROM pg_tables
WHERE schemaname = 'public';

-- 3. Public PostgREST exposure check for anon / authenticated (expected: 0 rows)
SELECT grantee, table_name, privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'public'
  AND grantee IN ('anon', 'authenticated');

-- 4. Public PostgREST function execution check (expected: 0 rows)
SELECT grantee, routine_name, privilege_type
FROM information_schema.role_routine_grants
WHERE routine_schema = 'public'
  AND grantee IN ('anon', 'authenticated', 'PUBLIC');

-- 5. Complete view inventory (expected: 19 views)
SELECT table_name
FROM information_schema.views
WHERE table_schema = 'public'
ORDER BY table_name;

-- 6. Complete function inventory (expected: 11 functions)
SELECT routine_name
FROM information_schema.routines
WHERE routine_schema = 'public'
ORDER BY routine_name;

-- 7. Seeded RBAC sanity check (expected: 3 roles, 5 modules, 36 permissions)
SELECT (SELECT count(*) FROM public.role WHERE NOT is_deleted)       AS roles,
       (SELECT count(*) FROM public.module WHERE NOT is_deleted)     AS modules,
       (SELECT count(*) FROM public.permission WHERE NOT is_deleted) AS permissions;
```

---

### 3. Automated Regression & Final Release Backup

#### Step 1: Run all automated Python DB checks against the primary database
```bash
python db/test_audit_user.py
python db/test_search_performance.py
```
**Expected:**
- `test_audit_user.py` prints six `PASS` lines and `All checks passed.`[cite: 4]
- `test_search_performance.py` prints four `PASS` lines (Customer search, Product price lookup, Employee search, Employee current-job lookup) and exits with code `0`[cite: 4].

#### Step 2: Take a clean pre-release backup and verify restore
```bash
# 1. Create backup (.dump + .counts.json inside backups/)
python db/backup_restore.py backup

# 2. Restore into the secondary scratch database with --clean and verify row counts
python db/backup_restore.py restore backups/hope_YYYYMMDD_HHMMSS.dump --yes --clean
```
**Expected:** Ends with `PASS  Every table has the same number of rows as the backup.`[cite: 4] Paste the terminal output (with credentials redacted) into your `S4-DBA-06` PR description.

---

### 4. Final Object Inventory for Developers & Testers

All database views and functions available to the Flask backend at the end of Sprint 4:

| Category | Object Name | Purpose |
|---|---|---|
| **Active Views** | `app_user_active`, `customer_active`, `department_active`, `employee_active`, `job_active`, `jobhistory_active`, `module_active`, `payment_active`, `permission_active`, `pricehist_active`, `product_active`, `role_active`, `sales_active`, `salesdetail_active`, `user_permission_active` | Soft-delete filtered (`WHERE NOT is_deleted`) base views; `app_user_active` omits `password_hash`[cite: 3]. |
| **Domain Views** | `product_current_price`, `employee_current_job`, `salesdetail_amounts`, `sales_totals`, `sales_balances`, `customer_balances` | Computed current prices, current HR assignments, historical line amounts, sale totals, and transaction/customer balances[cite: 3]. |
| **Report Views** | `rpt_product_master`, `rpt_active_employees`, `rpt_all_employees`, `rpt_employee_job_history` | Reports 1–4 (`reports.productMaster`, `reports.activeEmployees`, `reports.allEmployees`, `reports.empJobHistory`). |
| **Audit View** | `audit_log_view` | Enriches `audit_log` with `action_at_manila` and `changed_fields` (`text[]`). |
| **Domain Functions** | `price_as_of(prodcode, date)`, `employee_job_as_of(empno, date)`, `sales_total_amount(transno)`, `sales_balance_amount(transno)` | Date-effective price/job lookups and single-transaction total/balance helpers[cite: 3]. |
| **Report & Audit Functions** | `rpt_top_customers(start, end, top_n)`, `rpt_top_products(start, end, top_n)`, `rpt_top_sales(start, end, top_n)`, `search_audit_log(...)` | Parameterized Top-N date-range reports (Reports 5–7) and filtered paginated audit log search. |
| **Trigger & Audit Functions** | `audit_user()`, `audit_stamp(action)`, `trg_set_stamp()`, `trg_audit_log()`, `trg_check_children()`, `trg_block_hard_delete()`, `trg_protect_audit_log()` | Automatic audit trail, Manila timestamps, soft-delete child protection, and append-only enforcement[cite: 3]. |

---

### Release Sign-Off Checklist (Include in `S4-DBA-06` PR)

- [ ] `python db/migrate.py status` shows all 27 migrations `applied` on primary DB.
- [ ] Clean-slate rebuild of all 27 migrations succeeded on secondary scratch DB (`RESTORE_DATABASE_URL`).
- [ ] `anon` and `authenticated` have `0` table/view/routine grants (`rowsecurity = true` on all 17 tables)[cite: 3, 4].
- [ ] `python db/test_audit_user.py` and `python db/test_search_performance.py` both pass[cite: 4].
- [ ] `python db/backup_restore.py backup` + `restore --yes --clean` passed row-count verification[cite: 4].
- [ ] `DBAdminMarkDowns/DB_ADMIN_README.md` updated with Section 10 project layout and Addenda `S4-DBA-01` through `S4-DBA-06`[cite: 4].
- [ ] `.env` and `backups/` confirmed untracked in `git status`[cite: 4].

## END OF ADDENDUM S4-DBA-06
