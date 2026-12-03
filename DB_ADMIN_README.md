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


TBA



## 11. Who to ask


Database password, Supabase access, migration problems - DB Admin 
GitHub access, branch rules, pull request templates - Scrum Master 
Anything else - Post it in the GC 

---


## END OF MESSAGE 


---

## ADDENDA (one per task ID)

Each addendum below belongs to **one task** and can be read on its own. New tasks add a new addendum at the bottom.

| Addendum | Task | Migration file(s) | What it covers |
|---|---|---|---|
| [0](#addendum-0-how-to-run-the-examples-all-tasks) | All tasks | n/a | How to run the sample SQL safely |
| [S1-DBA-03](#addendum-s1-dba-03-login-and-rights-tables) | S1-DBA-03 | `20261101000100_auth_rights_tables.sql`, `20261101000200_auth_rights_soft_delete_and_lock_down.sql` | `app_user`, `role`, `module`, `permission`, `user_permission` |
| [S1-DBA-04](#addendum-s1-dba-04-password-reset-token-table) | S1-DBA-04 | `20261102000100_password_reset_token.sql` | `password_reset_token` |
| [S1-DBA-05](#addendum-s1-dba-05-seed-data) | S1-DBA-05 | `20261102000200_seed_roles_modules_rights.sql`, `20261102000300_seed_superadmin_accounts.sql`, `db/issue_set_password_links.py` | Roles, modules, the 36 rights, superadmin accounts, one-time set-password links |
| [S1-DBA-06](#addendum-s1-dba-06-logged-in-user-in-the-audit-trail) | S1-DBA-06 | `20261103000100_audit_user_logged_in_name.sql`, `db/test_audit_user.py` | `audit_user()`, `audit_log.action_by`, stamps |
| [S2-DBA-01](#addendum-s2-dba-01-customer-and-product-views-and-indexes) | S2-DBA-01 | `20261104000100_customer_product_indexes.sql` | `customer_active`, `product_active`, search and price indexes |
| [S2-DBA-02](#addendum-s2-dba-02-current-price-as-of-a-given-date) | S2-DBA-02 | `20261104000200_price_as_of.sql` | `price_as_of()`, `product_current_price` |
| [S2-DBA-03](#addendum-s2-dba-03-validation-constraints-payterm-unit) | S2-DBA-03 | `20261105000100_require_payterm_and_unit.sql` | `pay_ck`, `unit_ck`, required `payterm` and `unit` |
| [S2-DBA-04](#addendum-s2-dba-04-child-record-delete-checks-for-customer-and-product) | S2-DBA-04 | `20261105000200_child_delete_check_errors.sql` | `trg_check_children()`, delete-check indexes |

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
