## Running the app

Run everything from the project root.

### First-time setup

1. Create and activate a virtual environment.

   ```bash
   python -m venv .venv
   source .venv/Scripts/activate     # Git Bash on Windows
   # source .venv/bin/activate       # macOS / Linux
   # .venv\Scripts\Activate.ps1      # PowerShell
   ```

   Your prompt should now start with `(.venv)`.

2. Install the packages. Run this again after every `git pull` that changes `requirements.txt`.

   ```bash
   python -m pip install -r requirements.txt
   ```

3. Create your `.env` file from the example and set `DATABASE_URL` (see README.md for the database setup).

   ```bash
   cp .env.example .env
   ```

4. Add a `SECRET_KEY` to `.env`. Flask uses it to sign the login cookie, and the app will not start without it. This adds a fresh one without printing it:

   ```bash
   printf '\nSECRET_KEY=%s\n' "$(python -c "import secrets; print(secrets.token_hex(32))")" >> .env
   ```

   Each person uses their own key. Never commit `.env`.

5. Check that `.env` also has these two lines (they come from `.env.example`). If your `.env` is older than the S1-DBA-05 changes, add them. Without `APP_BASE_URL`, links in emails and in the set-password script point to the wrong place.

   ```
   APP_BASE_URL=http://127.0.0.1:5000
   SET_PASSWORD_PATH=/set-password
   ```

6. Email settings are optional while developing. Leave the `SMTP_*` lines empty and emails are printed in the Flask terminal instead of being sent. See the Email section below.

7. Apply the database migrations.

   ```bash
   python db/migrate.py up
   ```

   `python db/migrate.py status` lists which migrations are applied and which are pending.

### Start the app

```bash
flask --app app run --debug
```

Open http://127.0.0.1:5000. Stop the server with Ctrl+C. Debug mode reloads the app when you save a file.

## How accounts work

1. **Register.** Anyone can register on the landing page. New accounts get the role `user` and the status `pending`, and cannot sign in yet.
2. **Approval.** A superadmin approves a pending account with the Approve button on `/users`. That activates it and emails the person a one-time set-password link (step 3). Accounts also have an `is_blocked` flag, and a blocked account cannot sign in.
3. **First password.** New accounts have no password. They get a one-time set-password link by email: when a superadmin approves them, when an admin adds them, or from `db/issue_set_password_links.py`. The person opens the link and chooses a password. The link works once and expires after 7 days. The account cannot be used until the owner of that address opens the link, so registering with someone else's email gets a person nowhere. Passwords are stored only as bcrypt hashes.
4. **Sign in.** Use the Sign in button on the landing page. After signing in you land on `/home`, the main page (see Main page and modules). The session lasts 8 hours or until you log out.
5. **Forgot password.** The "Forgot your password?" link in the Sign in box opens `/forgot-password`. After the person enters their email, the app sends a one-time link to `/reset-password`. The link works once and expires after 30 minutes. Only accounts that are active, not blocked, and already have a password get a link, and each account gets at most one email per minute. The page gives the same answer whether or not the email has an account, so nobody can use it to find out who is registered. Accounts that have no password yet use the set-password link from step 3.
6. **User Management.** Admins and superadmins manage accounts on `/users`. See the next sections.
7. **Rights.** The Rights button on `/users` sets what a person may do, per action and grouped by module (Customer, Product, Human Resources, Sales, Reports). Every change is logged in `audit_log`.
8. **Main page and modules.** `/home` shows a sidebar and a tile for each module the person may open. That follows their role and rights, as described in Main page and modules.

A signed-in person who gets blocked is signed out on their next click.

### Issuing a set-password link

```bash
python db/issue_set_password_links.py --email person@example.com
```

- **Always pass `--email`.** Without it, the script reissues links for every matching account and cancels the links that were already sent.
- It only works for accounts that are `active`, not blocked, and have no password yet. It looks at superadmins by default. Add `--role all` for admins and users.
- The link is printed once and saved nowhere. Send it privately to its owner. Never paste it into the repo or a group chat.

## User Management

The "User Management" link on `/home`, which opens `/users`, is for admins and superadmins. Any other role gets 403. The page is a list with a search box, Add User, Edit and Block or Unblock.

| | Admin | Superadmin |
|---|---|---|
| Sees in the list | accounts with the role `user` | all accounts |
| Can add | users | users |
| Can edit the name of | users | everyone |
| Can block and unblock | users | everyone except themselves |
| Can approve pending accounts | no | yes |
| Can make or remove admins | no | yes, but not for themselves |
| Can set rights for | users | users and admins |

- **Hidden accounts.** Admin and Superadmin accounts are hidden from Admins. The limit is part of every database query, so an Admin cannot reach a Superadmin by guessing an id. They get "User not found."
- **Add User** creates an active account with the role `user` and no password, and emails a one-time set-password link that works once and lasts 7 days. Without `SMTP_*` settings, the link is printed in the Flask terminal. Admins are chosen with Make admin (below).
- **Edit User** changes the first and last name. The email is the sign-in name, so it cannot be changed here.
- **Block** signs the person out on their next click and stops them signing in until someone unblocks them. Nobody can block their own account, so an active superadmin always remains.
- **Approve** (superadmin only) activates a pending account. If the person has no password yet, it emails them a one-time set-password link. A pending account that is also blocked becomes active but stays blocked.
- **Make admin** and **Remove admin** (superadmin only) change an active account between `user` and `admin`. You cannot change your own role, a pending account must be approved first, and superadmin accounts are never changed here. They come from the database seed.
- **Last superadmin.** The system always keeps one active superadmin. Blocking the last one is refused, and its row carries a "Last superadmin" tag. The database step locks the active superadmins first, so two superadmins blocking each other at the same moment cannot leave none.
- **Rights.** The Rights button opens a dialog with the five modules, a box for each action (36 in all, read from the database), a box per module that ticks or unticks all of its actions, and All and None buttons. Nothing changes until Save. Superadmin accounts have no Rights button because they hold every right, and nobody can change a superadmin's rights.
- Unticking a right soft-deletes it and re-ticking restores it, as for every other table. Saving the same rights again changes nothing and writes nothing.
- **Audit trail.** Every right that actually changes writes one `audit_log` entry (`ADD`, `DELETE` or `RESTORE`, with the old and new row) in the same transaction as the change, so both are saved or neither. The database is told who is acting through the `app.username` setting, which `audit_user()` reads, and that name goes into `audit_log.action_by` and the `stamp` column. The name is the person's email cut to 32 characters, so it also fits the 60-character `stamp` of the HOPE tables. The app writes these entries because `user_permission` has no audit trigger. Do not attach `trg_audit_log` to it, or every change would be logged twice.
- Pending accounts are listed first. Deleted accounts never show. The list has no paging.

## Main page and modules

`/home` is the main page: a sidebar, a welcome line, and a tile for every module the person may open (Customer Management, Product Management, Human Resources, Sales, Reports).

- **Who sees which module.** A module appears when the person holds at least one right in it, so it follows the rights set in the Rights dialog. Each tile says how much they hold, for example "2 of 3 actions". Superadmins hold every right, so they see all five modules with every action.
- **User Management** is in the sidebar and as a tile for admins and superadmins only. That depends on the role, not on rights.
- **Module pages.** Every module now has its real screen: `/customers`, `/products`, `/hr/employees`, `/sales` and `/reports` (since S4-DEV-04). Their `/modules/...` addresses send people there. `MODULE_SCREENS` in `app/navigation.py` says which modules have one. The placeholder page (`module.html`, which lists a module's actions as "Allowed" or "Not allowed") is kept for a module added later without a screen.
- **The server checks it.** Without a right in a module, `/modules/<module>` answers 403 even if the address is typed by hand, and an unknown module answers 404. A 403 on a page shows a friendly "no access" screen, and a 403 on an `/api/` address returns JSON.
- **One rule, three places.** `app/navigation.py` decides which modules a person may open. The sidebar, the tiles and the server check all use it, so they cannot disagree. A change in rights shows on the next page load.
- `GET /api/me/rights` lists what the signed-in person may do, for screens and tests that need it.

## Customers

`/customers` lists the customers with their number, name, address and pay terms. The Customer tile and sidebar entry lead there. Users see active customers only. Admins and Superadmins also see deleted ones (see Deleted customers below).

- **Who can open it.** Anyone holding at least one Customer right (Add, Edit or Delete). The rights catalogue has no separate "view customer" right. Everyone else gets the "no access" screen, and superadmins always get in.
- **Search.** The box matches the customer number, name or address anywhere in the text, ignoring upper and lower case. The characters `%`, `_` and `!` are searched as plain text, not as wildcards.
- **Filter.** The pay-terms drop-down lists the terms that are in use (COD, 30D and 45D) and works together with the search. An unknown value in the address is ignored.
- **Sort and paging.** Click the Number, Name or Pay terms header to sort, and click again to reverse it. Customers with the same value stay in number order. The list shows 25 customers per page, and the sort, search and filter are kept when you move between pages. A page number that does not exist is corrected to the nearest real page.
- Empty names, addresses and pay terms show a dash.
- **Add and Edit** (S2-DEV-02) need the Add Customer and Edit Customer rights. The customer number cannot be changed after it is added, and a number that belongs to a deleted customer cannot be reused: the message says to restore that customer instead.

### Deleted customers (S2-DEV-03)

Deleting a customer is a soft delete: the row stays in the database with `is_deleted = true`, and Restore brings it back. The database triggers write the `DELETE` or `RESTORE` stamp and the `audit_log` entry, with the signed-in person's email as the actor.

| | User | Admin and Superadmin |
|---|---|---|
| Sees | active customers only, read from `customer_active`, without Status or Stamp | the Active, Inactive and All tabs (All is the default), with a count on each, deleted rows shaded, and the Status and Stamp columns |
| Delete | with the Delete Customer right | with the Delete Customer right (Superadmins hold every right) |
| Restore | never: deleted customers are hidden from them | with the Delete Customer right, from the Inactive or All tab |

- **Delete** asks for confirmation first, in a dialog that names the customer.
- **A customer with active sales cannot be deleted** (S2-DBA-04). The database refuses with error code `23503` and the constraint `has_active_children`, and the dialog shows its reason, for example "3 active sale(s) still exist for this customer." The app checks both the code and the constraint name, because `23503` is also an ordinary foreign key error. Delete the sales first. Restoring is never refused.
- A deleted customer has no Edit or Delete button, only Restore. Editing one through the API answers 404.
- Restore uses the Delete Customer right because the rights catalogue has no separate restore right. Undoing a delete is treated as part of deleting.
- The tabs, search, pay-terms filter and sort all work together, and the tab is kept when you search, sort or change page. The counts on the tabs follow the search and filter. A `?status=` value is ignored for Users, so they cannot reach deleted rows by editing the address.
- On narrow screens the table scrolls sideways inside its box and the Actions column stays pinned on the right, so the buttons are always in reach. On phones the buttons stack.
- `SPRINT2_TEST_DATA_ASSUMPTIONS.md` lists the records to test with: `D0004` is the deleted one, `C0001` has 3 sales, `C0015` has 1, and `D0001` to `D0003` and `D0005` can be deleted.

## Products

`/products` lists the products with their code, description, unit and current price (S2-DEV-04). The Product tile and sidebar entry lead there.

- **Who can open it.** Anyone holding at least one Product right (Add, Edit or Delete Product, or Add, Edit or Delete Price). There is no separate "view product" right. Everyone else gets the "no access" screen.
- **Users** see active products only, read from the `product_current_price` view, without Status or Stamp. **Admins and Superadmins** read the `product` table with the Active, Inactive and All tabs, the shaded deleted rows and the Status and Stamp columns, exactly as on the customer list.
- **Current price.** The price that applies today in Philippine time, from the database function `price_as_of()` (S2-DBA-02). A future-dated price is ignored until its date, and a deleted price row is skipped. A product with no price yet shows a dash. Prices show two decimals with a thousands separator, for example `1,250.00`. The app never works out prices itself, so every screen and report agrees.
- **Search.** The box matches the product code or description anywhere in the text, ignoring upper and lower case. `%`, `_` and `!` are searched as plain text. Only these two columns are searched, because they have the search indexes (S2-DBA-01).
- **Filter.** The unit drop-down lists the units in use (`pc`, `ea`, `mtr`, `pkg`, `ltr`) and works together with the search.
- **Sort and paging.** Click Code, Description, Unit or Current price to sort, and click again to reverse it. Products without a price always go last. 25 products per page, and the search, filter, tab and sort are kept between pages.
- The expected counts for testing are in `SPRINT2_TEST_DATA_ASSUMPTIONS.md` (64 active, 1 inactive, 65 in all, and the search and unit counts).

### Add and Edit Product (S2-DEV-05)

- **Add Product** (right `products.add`) asks for the code, description and unit, all required. The code is 1 to 6 letters or digits and is saved in capitals. The description is up to 30 characters. The unit is chosen from `pc`, `ea`, `mtr`, `pkg` and `ltr`, the same list as the database rule (`unit_ck`, required since S2-DBA-03).
- **Edit Product** (right `products.edit`) changes the description and unit. The code cannot be changed. Deleted products have no Edit button, and editing one through the API answers 404.
- **No price on the form.** A new product has no price, so the list shows a dash until a price is added to its price history (Add Price, S2-DEV-07). The message after Add says so.
- A code that is already taken is refused, whatever its case. So is a code that belongs to a deleted product, because the deleted row still holds it: the message says to restore that product instead.
- Each error appears under its box. The database stamps the row `ADD` or `EDIT` with the person's email and writes the `audit_log` entry. Saving without changing anything keeps the old stamp and writes nothing.
- The buttons follow the rights, and the server checks the right again on every save. A person with only a price right can open the list but sees no Add or Edit button.

### Delete and Restore Product (S2-DEV-06)

Works like customers (see Deleted customers above): Delete needs the Delete Product right, Restore needs Admin or Superadmin plus that right, both ask for confirmation, and the database writes the `DELETE` or `RESTORE` stamp and the `audit_log` entry.

- **A product with active sale lines or active prices cannot be deleted** (S2-DBA-04). The dialog shows the database's reason, for example "0 active sale line(s) and 1 active price(s) still exist for this product." Every sample product has at least one price, so its prices have to be deleted first, in the price history (Delete Price, S2-DEV-07). The demo products `DM0006` (no price) and `DM0008` (one price) are there for testing this.
- **Deleting a product never deletes its prices for you**, and restoring a product does not restore them. Prices have their own Delete Price right, so a person who may delete products is not automatically allowed to delete prices. If the team decides that deleting a product should also delete its prices, that is a change to `set_product_deleted()` in `app/products.py`.
- A person who tries to add the code of a deleted product is told how to get it back: "Restore it from the Inactive tab" if they can, "Restoring it needs the Delete Product right" for an Admin without that right, and "Ask an admin to restore it" for a User. Customers give the same three answers.

### Price history (S2-DEV-07)

`/prices` lists every price row, and `/prices?product=CODE` one product's history with its price today. The Price history button on `/products` and each price in the product list lead there. Anyone with a Product right can open it. Users see active prices of active products only. Admins and Superadmins get the Active / Inactive / All tabs, the shaded deleted rows and the Status and Stamp columns, as on the other lists.

- **Applies.** Each price is labelled **Today** (the price `price_as_of()` gives for today in Philippine time), **Scheduled** (a later date: it takes over on that date) or **Earlier**. Newest dates come first.
- **Add Price** (right `products.priceAdd`) asks for the product, the effective date (today is filled in) and the unit price. The price must be more than 0, have at most 2 decimals and be 99,999,999.99 or less (`unitprice` is `DECIMAL(10,2)`). `1,250.50` may be typed with the comma. A deleted product gets no new prices.
- **Edit Price** (`products.priceEdit`) changes the date and the amount. **Delete Price** (`products.priceDelete`) soft-deletes it, and Admins and Superadmins with that right can restore it.
- **One price per product per date.** The date of an active price cannot be used again ("Edit that price instead"). A deleted price still holds its date (S2-DBA-02), so its date cannot be reused either: the message says to restore it.

**Prices that sales used are locked.** The sales views do not store prices. They look up `price_as_of(product, sale date)` every time (the views `salesdetail_amounts` and `sales_totals`, and the payment balance view built on them). Changing a price that sales used would silently change the amount and balance of those sales, and guide 2.5 says old sales keep the price they were sold at. So the app refuses, and says which sales are in the way:

| Action | Refused when | Message, for example |
|---|---|---|
| Edit or Delete | sale lines are dated from this price's date up to the next price | "This price is used by 6 sale line(s) dated 2010-08-30 to 2011-03-02, so it cannot be changed. Add a new price with a later date instead." |
| Add, or Edit to a new date | sale lines would fall between the new date and the next price | "4 sale line(s) dated 2011-02-01 to 2011-03-02 would take this price, and their amounts would change. Use a date after 2011-03-02." |
| Restore | the same, for the restored date | "... would take it, and their amounts would change." |

- Locked rows show **Used by N sale lines** and a **Locked** label instead of Edit and Delete. The server checks again on every save, inside the same transaction, with the product row locked so two people cannot slip a change past each other.
- A new price dated today or later never touches old sales, so changing prices from now on always works. A mistake can be fixed as long as no sale has used the price yet.
- The database does not enforce this lock. Saving through the SQL Editor can still re-price old sales.

### Product page (S2-DEV-08)

`/products/<code>` shows one product. Each product code in the list links there.

- **Current price.** The big number is `price_as_of()` for today in Philippine time, the same value as the list, the price history and every report (S2-DBA-02), with the date it started. A product with no price shows a dash and "No price applies today".
- **Scheduled change.** If a later price exists, the page says what it changes to and when, for example "Changes to 14.50 on 2027-01-01".
- **Facts.** How many active prices the product has and how many active sale lines it was sold in. Admins and Superadmins also see its Status and its last change (the stamp).
- **Recent prices.** The 5 newest, labelled Today, Scheduled or Earlier, with a link to the full price history ("Manage prices" for people with a price right).
- **Actions.** Edit, Delete and Restore follow the same rights as on the list. A User who deletes the product from its page goes back to the list, because deleted products are hidden from Users. An Admin stays on the page, which then offers Restore. Users get 404 for a deleted product's page.

### Shared list pieces

The customer and product lists share these, so the HR and sales lists in later sprints can reuse them:

| File | What it holds |
|---|---|
| `app/listing.py` | `like_pattern()` for searches, `list_status()` for the tab a role may see, `page_bounds()`, `split_stamp()`, and the guide 3.3 settings (`SEE_DELETED_ROLES`, `ADMIN_DEFAULT_STATUS`) |
| `templates/partials/_status_tabs.html` | The Active / Inactive / All tabs with counts |
| `templates/partials/_status_cells.html` | The Status and Stamp cells of one row |
| `templates/partials/_pager.html` | Previous / Next paging |
| `static/js/forms.js` | `HopeForms`: `callApi()`, `openModal()`, `submitForm()` with errors under each box, and the note shown after a save reloads the page. Load it before the screen's own script. |
| `clean_text()` in `app/listing.py` | The check for one required text box: trimmed, not empty, no control characters, not too long |
| `app/records.py` | Soft delete and restore for any table: `set_record_deleted()` (locks the row, reads the database's `has_active_children` refusal), `change_response()` (the JSON answers), `can_restore()` and `restore_hint()`. Add a table to `SOFT_DELETE_TABLES` to use it. |
| `templates/partials/_confirm_dialog.html` and `wireDeleteRestore()` in `forms.js` | The Delete / Restore confirm dialog. Buttons carry `data-delete` or `data-restore` with the key, and `data-name`. Set `confirm_delete_hint` before the include for a second line shown only when deleting. |
| `wireAddEdit()` in `forms.js` | The Add and Edit dialogs for a record with a one-part key: give it the dialogs, the API address, the key's name, how to fill the Edit form and what Edit sends. `departments.js` and `jobs.js` show the whole setup in 20 lines each. |
| `templates/partials/_hr_nav.html` | The Human Resources sub-menu. Set `hr_current` to mark the screen a page belongs to (the profile belongs to Employees). |
| `templates/partials/_employee_edit_dialog.html` | The Edit Employee dialog, shared by the Employees list and the profile |
| `parse_date()` and `today()` in `app/listing.py` | A typed YYYY-MM-DD date checked to be real and between 1900 and 2100, and today's date in the Philippines from the database |
| `label-row`, `link-button` and `field-help` in `_app_shell_style.html` | A label with a small action beside it (such as Clear), and a help line under a box |
| `field-pair`, `phone-hide`, `phone-only` and `date-text` in `_app_shell_style.html` | Two short boxes side by side in a dialog (stacked on narrow screens); a column hidden on phones, and a line shown only on phones (the employee number moves under the name); a date that never breaks at its hyphens |
| `filter-field` in `_app_shell_style.html` | A labelled box in the toolbar, such as the From and To dates on Sales |
| `toolbar-break`, `filter-select` and `sub-line` in `_app_shell_style.html` | A list with several filters: put `<span class="toolbar-break"></span>` after the search box and give each filter `class="filter-select"`, so the filters share the next row (one per row on phones). `sub-line` is a second, quieter line in a cell, such as the department under a job. |

Every dialog opened through `forms.js` puts the keyboard focus inside it: on the first box for Add and Edit, and on Cancel for Delete, so pressing Enter by accident never deletes anything.

## Human Resources

The Human Resources tile and sidebar entry open `/hr/employees`, the first HR screen (`MODULE_SCREENS` in `app/navigation.py`). A sub-menu at the top of each HR page leads to the others as they are built: add each one to `HR_SCREENS` in `app/routes/hr.py`. Any one HR right opens the HR screens, as for the other modules, except Job history, which holds salaries and needs View Job History (a third value in `HR_SCREENS` names a right a screen needs; `screens_for()` leaves it out of the sub-menu for everyone else).

### Employees (S3-DEV-03)

`/hr/employees` lists the employees with their number, name, job and department **today**, hire date and separation date. On phones the number moves under the name, so the table fits.

- **Job and department** come from the database (S3-DBA-01), never from app code: Users read `employee_current_job`, and Admins read `employee` with `employee_job_as_of()`, so deleted employees can appear too. A job change dated in the future does not show until its date: `E0001` is Team Lead until 2027-02-01. An employee with no job history yet shows a dash. They share one column, the job with its department under it, and its header sorts by either. The hire and separation dates share one column the same way ("Left 2026-08-31" under the hire date, or "Leaves" for a date still to come).
- **No salary**, on purpose. Salary belongs to the job history and only the View Job History right may see it (S3-DEV-08).
- **Users** see active employees only. **Admins and Superadmins** get the Active / Inactive / All tabs (39 / 1 / 40), shaded deleted rows and the Status and Stamp columns.
- **Search** matches the employee number, last name or first name, ignoring case. These are the three columns the DB Admin indexed (S3-DBA-06), and the search counts in `SPRINT3_TEST_DATA_ASSUMPTIONS_S3-DBA-05.md` all match. Tell the DB Admin before searching another column. `%` and `_` are searched as plain characters.
- **Filters:** department today, job today (with **No job yet** for new hires), and **Still employed** or **Left the company**. Someone whose separation date has passed has left; a separation date still to come counts as still employed. Leaving is not the same as a deleted record (guide 2.3): `E0002` has left but is still an Active record. Only active departments and jobs are offered, and any other value in the address is ignored.
- **Sort** by number, name (the default), job, department, hire date or separation date.
- The **Employees today** counts on the Departments and Jobs pages link here with the matching filters, and the two numbers always agree.
- Each name opens the employee's profile. For people with View Job History, each job title opens their job history.

### Add and Edit Employee (S3-DEV-04)

**Add Employee** (`hr.empAdd`) and **Edit** on each active row (`hr.empEdit`) open a dialog with every field of the employee table except the separation date, which S3-DEV-05 handles. Every field is required.

| Field | Rule |
|---|---|
| Employee number | 1 to 5 letters or digits, saved in capitals (`empNo VARCHAR(5)`). Add only: it never changes, because job history, sales and accounts point to it. A number already used, by an active or a deleted employee, is refused, and for a deleted one the message says who can restore it. |
| Last name, first name | Up to 15 characters each, trimmed. Any character but tabs, line breaks and other control characters, so names such as O'Brien-Lee work. |
| Gender | Female or Male only (`gender_ck`) |
| Birth date | A real date from 1900, not in the future, and at least 15 years before the hire date (the youngest working age under Philippine law; the youngest sample employee was 17) |
| Hire date | A real date from 1900, at most a year ahead, so a new hire can be entered before the first day. On Edit it may not be after the separation date, or after the first active job history row. |

- The browser checks the required boxes and the date limits first, and the server checks everything again. Each message appears under its box.
- A new employee has no job: the list shows a dash, and the **No job yet** filter finds them until the first job history row is added (S3-DEV-06).
- The date rules are constants at the top of `app/employees.py` (`MIN_AGE_AT_HIRE`, `HIRE_DAYS_AHEAD`). All 40 sample and demo employees pass them as they are, so editing any of them never fails on old data.
- `parse_date()` and `today()` moved from `app/prices.py` to `app/listing.py`, so every form reads dates and "today in the Philippines" the same way.

### Delete, Restore and the separation date (S3-DEV-05)

**Leaving the company is not deleting the record** (guide 2.3), and the screen keeps them apart:

- **Separation date** (Edit Employee, `hr.empEdit`): an optional box at the bottom of the Edit dialog, with a **Clear** button beside it. It is the person's last day. They stay an active record, with their job history and sales, and the list shows "Left 2026-08-31" (or "Leaves" for a date still to come) and finds them under **Left the company**. Clearing it means they work here again.
  - It must be on or after the hire date, on or after their last job change, and on or after their last sale, because nobody changes jobs or sells after leaving. It can be at most a year ahead. Deleted job history rows and sales do not count.
  - The API keeps the date when `sepdate` is left out of the request, and clears it when it is empty or null, so an older client cannot wipe it by accident.
  - All 40 sample and demo employees pass these rules as they are.
- **Delete** (`hr.empDelete`) is for a record entered by mistake, and its confirm dialog says so. **The database refuses while job history, sales or a user account point to the employee** (S3-DBA-04), and the dialog shows how many of each, for example "2 active job history row(s), 0 active sale(s) and 0 active account(s) still exist for this employee." for `00001`. So in practice only a new record with nothing attached can go, such as `E0004`.
- **Restore** needs Admin or Superadmin and the Delete Employee right. The separation date and job history stay as they were: restoring `E0003` makes it active again, still with "Left 2025-12-31".
- **For Sprint 4:** the New Sale form should offer only salespeople employed on the sale date, so the "no sale after leaving" rule holds from the sales side too.

### Job history (S3-DEV-06)

`/hr/job-history` lists the job records: who, from which date, which job in which department, and the salary. `?employee=E0001` shows one employee's records, newest first, under a card with their job today, hire date and separation date. The job titles on the Employees list link there.

- **The whole screen needs View Job History** (`hr.jhView`), because it is mostly salaries. Without it, the sub-menu leaves Job history out, the job titles on the Employees list are plain text, and the page and the record API answer 403. S3-DEV-08 extends the same rule to the profile and checks every other screen.
- Each record is marked **Current** (the job today, from `employee_job_as_of()`), **Scheduled** (a date still to come), **Earlier**, or **Last job** (the current record of someone who has left). `E0001` shows Department Head scheduled for 2027-02-01, Team Lead current, Support Agent earlier.
- **Users** see active records of active employees. **Admins and Superadmins** get the tabs (63 / 2 / 65), shaded deleted rows and the Status and Stamp columns, and can open a deleted employee's history read-only.
- **Search** (all employees) matches the employee number, last name or first name. **Sort** by employee, effective date or salary.
- **Add Job Record** (`hr.jhAdd`) is for a promotion or a transfer: a new record with a later date, so the history keeps the old job. It starts from the employee's job and department today, so a promotion only changes the job and a transfer only the department. A new hire's first job is added the same way.
- **Edit** (`hr.jhEdit`) is for fixing a mistake, and can change the job, department, date and salary. Saving with nothing changed writes no stamp.
- **Delete** (`hr.jhDelete`) and **Restore** (Admin or Superadmin with Delete Job History). The job today moves to the record before it.

| Rule | Message |
|---|---|
| One active record per employee per date (S3-DBA-02) | "This employee already has a job record starting on that date." (also when restoring onto a used date) |
| A deleted record with the same job and date (the primary key counts deleted rows) | "A deleted job record has this job and date." plus who can restore it |
| On or after the hire date, and on or before the separation date | "They were hired on ...", "They left on ..." (the same rules S3-DEV-04 and S3-DEV-05 check from the employee's side) |
| At most a year ahead | "A change can be scheduled at most a year ahead ..." |
| Active employee, job and department | A deleted employee, job or department is refused; restoring a record whose job or department was deleted since says to restore that first |
| Salary 0 to 99,999,999.99, at most 2 decimals (`salary DECIMAL(10,2) CHECK (salary >= 0)`) | Commas are allowed when typing, so 35,000 works |

The employee row is locked while a record is saved, so a job change and an edit of the hire or separation date take turns.

### Employee profile (S3-DEV-07)

`/hr/employees/E0001` shows one employee. Any HR right opens it, as for the list; Users cannot open a deleted employee's (404), Admins see it marked Inactive with Restore.

- **The header** has everything about the person **except salary**: number, gender, birth date and age, hire date, separation ("Still employed", "Left ..." or "Leaves ..."), length of service (to the separation date for someone who left), the job and department today and since when, and how many job records and sales point to them. Admins also see the status and the last change.
- **Edit, Delete and Restore** sit in the heading and use the same dialogs as the list. After a delete, someone who cannot see deleted employees goes back to the list; an Admin stays on the profile, now Inactive.
- **The job timeline** needs View Job History, because it shows salaries (S3-TST-04: "Employee profile header: no salary", "Job timeline: hidden or not available"). Without the right the page says so and shows no salary anywhere. With it, the employee's active job records appear newest first, between a "Hired" mark at the bottom and a "Left the company" mark at the top for someone who left. Each record shows:
  - its dates: from the effective date to the day before the next record (or the separation date), or "to now";
  - Current, Scheduled ("starts in 55 days") or Last job;
  - what changed: First job, Job change, Transfer (same job, another department), Job and department change, or Salary change. The words are neutral on purpose: a new job is not always a promotion;
  - how long it lasted ("5 months", "so far" for the current one), and the salary with its change from the record before ("+24.2%").
- **Open job history** leads to the job history screen to add, edit or delete records. A new hire with no record yet gets an "Add the first job" link there for people with Add Job History.
- `employee_profile()` in `app/employees.py` builds the header and `job_timeline()` in `app/jobhistory.py` the timeline. The job today comes from `employee_job_as_of()`, like everywhere else.

### Salary visibility (S3-DEV-08)

**Only View Job History (`hr.jhView`) may see a salary**, anywhere (S3-TST-04). It is one rule in one place: `SALARY_RIGHT` in `app/permissions.py`, with `can_view_salary(granted)` for pages that decide inside.

| Where a salary can appear | Without View Job History |
|---|---|
| Job history screen and `GET /api/job-history/...` | 403, and Job history is left out of the HR sub-menu |
| Profile | The header never has one. The job timeline is replaced by a note. |
| Employee list, its filters and `GET /api/employees/...` | No salary column or field, for anyone |
| Departments, Jobs, Home | Counts only |
| Add, Edit and Delete Job History without View | They can be granted, but the screen they are used on needs View. The answer to an add or edit only repeats what was sent, and a refusal never names a salary. |

- **Every route that answers with salaries is marked** with `@shows_salary`, straight under its `@blueprint.get(...)` line. `flask rights` fails if such a route does not check `@right_required(SALARY_RIGHT)`, and lists where salaries are shown. A page that adds them only for View Job History in its own code (the profile) is marked `@shows_salary_when_allowed` instead, so a reviewer knows where to look.
- **For Sprint 4:** the Employee Job History report (S4-DEV-04) and any export that includes salary must be marked `@shows_salary` and also check View Job History, on top of its report right.
- **The Rights dialog** says under View Job History that it is the only right that shows salaries, and warns when Add, Edit or Delete Job History is ticked without it ("... can only be used together with View Job History"). The warning does not stop the save.
- Pages behind sign-in already send `Cache-Control: no-store`, so the browser does not keep a page with salaries after logout.
- **The salary leak test** opens every HR page and read API (341 addresses: every employee, department, job and job record, every filter, sort and tab) as a User and an Admin with every HR right but View Job History, and as someone with only Add, Edit and Delete Job History, and looks for every salary on file. It finds none, and with View Job History every salary is where it should be. Breaking the profile on purpose (showing the timeline to everyone) makes it fail on every profile.

### Departments (S3-DEV-01)

`/hr/departments` lists the departments with their code, name, how many people work in each **today**, and how many active job history rows use it.

- **Employees today** counts active employee records whose current job (`employee_current_job`, S3-DBA-01) is in the department, leaving out anyone whose separation date has passed. Leaving the company and a deleted record are different things (guide 2.3).
- **Users** see active departments only, from `department_active`. **Admins and Superadmins** get the Active / Inactive / All tabs, shaded deleted rows and the Status and Stamp columns, like every other list.
- **Search** matches the code or name. **Sort** by code, name or employees today.
- **Add Department** (`hr.deptAdd`): a code of 1 to 3 letters or digits, saved in capitals, and a name of up to 20 characters (`deptCode VARCHAR(3)`, `deptName VARCHAR(20)`). A code already used, or used by a deleted department, is refused, and the second case says to restore it.
- **Edit Department** (`hr.deptEdit`) renames it. The code cannot change, because job history rows point to it.
- **Delete Department** (`hr.deptDelete`) asks for confirmation. **The database refuses while active job history uses the department** (S3-DBA-04), and the dialog shows its reason, for example "7 active job history row(s) still use this department." for `IT`. Every sample department is in use. The demo department `DP3` is unused, so it can be deleted, and `DP2` is the deleted one for testing Restore.
- **Restore** needs Admin or Superadmin and the Delete Department right.
- The test cases and starting counts (10 active, 1 inactive, 11 in all) are in `SPRINT3_TEST_DATA_ASSUMPTIONS_S3-DBA-05.md`.

### Jobs (S3-DEV-02)

`/hr/jobs` is the second item in the HR sub-menu. It works like Departments, on the `job` table: code, title, how many people hold the job **today**, and how many active job history rows use it.

- **Employees today** counts each active employee once, by their current job (`employee_current_job`), leaving out anyone whose separation date has passed. A future job change does not count yet: `E0001` counts under `DJ02` Team Lead until the move to `DJ05` Department Head takes effect.
- **Users** see active jobs only, from `job_active`. **Admins and Superadmins** get the tabs, shaded deleted rows and the Status and Stamp columns.
- **Search** matches the code or title. **Sort** by code, title or employees today.
- **Add Job** (`hr.jobAdd`): a code of 1 to 4 letters or digits, saved in capitals, and a title of up to 20 characters (`jobCode VARCHAR(4)`, `jobDesc VARCHAR(20)`). A code already used, or used by a deleted job, is refused, and the second case says to restore it.
- **Edit Job** (`hr.jobEdit`) changes the title. The code cannot change, because job history rows point to it.
- **Delete Job** (`hr.jobDelete`) asks for confirmation. **The database refuses while active job history uses the job**, and the dialog shows its reason, for example "13 active job history row(s) still use this job." for `SA1`. The unused jobs `DJ04` (its title is exactly 20 characters) and `HRS` can be deleted, and `DJ03` Legacy Role is the deleted one for testing Restore.
- **Restore** needs Admin or Superadmin and the Delete Job right.
- Starting counts: 18 active, 1 inactive, 19 in all (`SPRINT3_TEST_DATA_ASSUMPTIONS_S3-DBA-05.md`).

## Sales

The Sales tile and sidebar entry open `/sales`. Any one Sales right opens it, as for the other modules.

### Sales list and New Sale (S4-DEV-01)

- **The list** shows each sale's transaction number, date, customer, salesperson, number of items and total, newest first. Users read the DB Admin's `sales_totals` view (S4-DBA-01), so every total uses each product's price on the sale's date, the same as every report will. The summary line also gives the total of everything that matches, for example "Showing 1–25 of 124 sales · 688,935.47 in all".
- **Search** matches the transaction number, the customer's number or name, or the salesperson's number or name. **From** and **To** narrow it to a period (both days included; a reversed range is read the right way round). **Sort** by transaction, date, customer, salesperson or total.
- **Admins and Superadmins** get the Active / Inactive / All tabs. A deleted sale shows without a total, because its lines no longer count.
- On phones the date sits under the transaction number, the salesperson under the customer ("by Don King") and the item count under the total, so the total always shows.
- **New Sale** (`sales.add`) creates the sale's header: the sale date (today or earlier, never in the future), the customer and the salesperson. Saving opens the new sale's page, where its items are added (S4-DEV-02).
  - **The transaction number is given automatically**: `TR` and six digits, one more than the highest number used so far, deleted sales included, so a number is never given twice. The dialog shows the next number, and the server fixes it when the sale is saved. Saves at the same moment take turns (a lock), so two never get the same number. Numbers in any other form (a test row such as `TEST9999`) are not counted.
  - **Customer**: active customers only. **Salesperson**: only employees who work here on the sale date, hired on or before it and not yet left. The list changes with the date, and the server checks again. This is the other half of the S3-DEV-05 rule: a separation date can never fall before that person's last sale.
  - The customer and the salesperson are locked while the sale is saved, so neither can be deleted, and the salesperson's separation date cannot move, at the same moment.
- **Not in any Sprint 4 task: Edit Sale** as a screen. Editing a sale's date would change what its items cost, because prices are looked up by date, so it needs its own rules (see the questions in the S4-DEV-01 hand-over). Its right (`sales.edit`) records payments (S4-DEV-03). Delete Sale was built in S4-DEV-07 (below).

### Sale page and items (S4-DEV-02)

- **Each sale has its own page**, `/sales/<transno>` (for example `/sales/TR000001`). The transaction numbers in the list link to it, and New Sale opens it right after saving. Any Sales right opens it and shows the sale's header: date, customer and pay term, salesperson, number of items and total. Users cannot open a deleted sale (404). Admins and Superadmins can, read-only, with its status and stamp.
- **The items need View Sale Details** (`sales.detailView`). Without it the page says so and shows no item and no unit price. The total stays, as on the list.
- **The table** gives each item's product (code and description), quantity, unit price and amount, and the total under it. On phones the quantity and unit price move under the amount ("10 pc at 8.37"), so the table fits a 360 px screen. Admins also see deleted items, shaded and listed last, with their status and stamp (on phones, an "Inactive" label under the product).
- **The unit price is never stored, and no amount is worked out in Python.** A line holds only the product and the quantity. Its price is `price_as_of(prodcode, salesdate)`, the product's price on the sale's date, and every amount and total on the page comes from the DB Admin's `salesdetail_amounts` and `sales_totals` views (S4-DBA-01), so the page, the list and the reports always agree. For example AM0003 is 20.43 on TR000001 (2010-06-27), though it costs 21.45 today. Price history already refuses changes that would reprice a sale (S2-DEV-07), so these amounts stay as sold.
- **Add Item** (`sales.detailAdd`): choose a product and type the quantity. The dialog fills in the unit price on the sale's date and shows the amount as you type. The server checks everything again. Only active products are listed. A product without a price on the sale's date is listed but cannot be chosen ("no price on this date"): add its price in Price history first. A product already on the sale cannot be chosen either: edit that item's quantity instead.
- **Edit Item** (`sales.detailEdit`) changes the quantity only. To sell another product, delete the item and add one. Saving the same quantity changes nothing, so it leaves no stamp or audit entry.
- **Delete Item** (`sales.detailDelete`) soft-deletes the line, and the totals stop counting it. **Restore** (Admin or Superadmin, with Delete Sale Detail) brings it back, checked like a new item: the product must be active and still have a price on the sale's date. A sale cannot hold the same product twice, deleted lines included (the table's primary key), so adding a product whose deleted line is still there says to restore that line, or who can.
- **Quantity**: more than 0, at most 2 decimals and at most 99,999,999.99. Products counted per piece, each or package (`pc`, `ea`, `pkg`) take whole numbers only. Metres and litres (`mtr`, `ltr`) take decimals. A thousands separator is fine (1,000).
- **No item, and no sale, may total more than 9,999,999,999.99.** The views hold amounts as `numeric(12,2)`, and one bigger number would make them fail, which would break the sales list and every report for everyone. Add, Edit and Restore all check it.
- **Locks.** Changes to one sale's items take turns (the sale row is locked), so two people cannot add the same product, or push the total over the limit, at the same moment. Adding, editing and restoring an item also lock the product, as Price history does, so a price cannot change for the sale's date while an item is being saved, and Price history's "used by sales" check always sees every item.
- A deleted sale's items cannot change.
- **Rights dialog**: Add, Edit and Delete Sale Detail do nothing without View Sale Details, and the dialog warns when they are given without it, as it does for the job history rights. Since S4-DEV-07 the server enforces it too: every item change needs its own right and View Sale Details.
- The sale page's Add Item button sits beside the Items heading (since S4-DEV-03, when Payments got their own button).

### Payments (S4-DEV-03)

- **Payments are on the sale page**, under the items. Anyone who can open the sale sees them, with the receipt number, date and amount, and under them what has been paid and what is left. The header shows **Paid** and **Balance** with the payment status: Unpaid, Partial, Paid, or No items. All of it comes from the DB Admin's `sales_balances` view (S4-DBA-02), so nothing is added up in Python and a deleted payment stops counting at once. An overpaid sale (TR000093 in the sample data) says by how much.
- **Rights.** The rights catalogue (guide 3.8) has no payment rights, so **Record Payment** takes **Edit Sale** (`sales.edit`) and **Delete Payment** takes **Delete Sale** (`sales.delete`). Restore takes Admin or Superadmin and Delete Sale, as everywhere. The Rights dialog says so beside those two rights. The table is `RIGHTS` in `app/payments.py`: if the team adds payment rights to the catalogue later, only that table changes.
- **Record Payment** opens a dialog with the date (today) and the amount (the whole balance) filled in, and shows what will be left. Change the amount for a part payment.
  - **The receipt number is given automatically**: `OR` and six digits, one more than the highest used so far, deleted payments included, so a number is never given twice. The sample data ends at OR000165, so the first new one is OR000166. Saves at the same moment take turns (a lock), as with sale numbers.
  - **Date**: on or after the sale's date, and not in the future.
  - **Amount**: more than 0, at most 2 decimals, at most 99,999,999.99 for one payment (the column's limit), and never more than the balance. A sale is never overpaid through the app.
  - A sale without items, a paid sale and a deleted sale take no payment, and their pages show no Record Payment button.
- **A payment is never edited.** A wrong one is deleted and recorded again. **Delete** takes it out of the balance at once. **Restore** is checked like a new payment, so it is refused if the sale is paid without it, or its amount is now more than the balance.
- **Items and payments stay in step.** Adding items raises the balance (the DBA's TC-06). A smaller quantity or a deleted item that would take the total below what has been paid is refused ("Payments of 600.00 are recorded for this sale, more than its total would become (485.00)."): delete a payment first. Adding an item is never refused for this.
- **Locks.** A payment locks the sale while it checks the balance and saves, and so does every item change. Without that, a payment could pass the check with a balance that an item change was lowering at the same moment, and overpay the sale.
- **Sample data, left as it is:** TR000093 is overpaid by 1,000.00, and three payments (OR000001, OR000044, OR000051) are dated before their sales. The rules apply to new payments only.

### Delete and restore a sale; Sale and Sale Detail rights (S4-DEV-07)

- **Delete Sale** (`sales.delete`) is on each row of the Sales list and at the top of the sale's page. It follows the DB Admin's rule (S4-DBA-05): **no silent cascade**. The database refuses to delete a sale that still has active items or payments (`has_active_children`, 23503), and the dialog shows its reason as it is, for example "2 active sale line(s) and 1 active payment(s) still exist for this sale." So a sale's payments and items are deleted on its page first. (Because of the S4-DEV-03 rule that a total may not fall below what was paid, the payments go before the last item.) The sale's page says beforehand what is still in the way ("It still has 2 items and 1 payment"); an empty sale is deleted at once.
- A deleted sale leaves the Sales list, every total, balance and report. Its stamp reads `DELETE <user> <time>` and `audit_log` gets a DELETE entry (the database's triggers). A user who deletes a sale from its page goes back to the list, since users cannot open a deleted sale.
- **Restore** (Admin or Superadmin, with Delete Sale) is on the Inactive and All tabs and on the deleted sale's page. The stamp reads `RESTORE <user> <time>`. As the DB Admin asks, the dialog and the note after it say that **the sale comes back without its items and payments**: they stay deleted until they are restored one by one on its page.
  - The database never refuses a restore, so the app checks what a new sale needs: the customer must not be deleted, and the salesperson must not be deleted and must have worked here on the sale's date (their separation date may have moved while the sale was deleted). Otherwise the restore is refused and says which record to fix.
- **Status and stamp**: Admins see each sale's status and stamp on the list (one column) and on its page ("Last change"), and a deleted sale's page says nothing on it can change until it is restored.
- **Rights, enforced on the server and in the buttons**:

| Action | Right | Where |
|---|---|---|
| New Sale | `sales.add` | Sales list |
| Delete Sale | `sales.delete` | Sales list, sale page |
| Restore Sale | Admin or Superadmin, and `sales.delete` | Inactive tab, deleted sale's page |
| See items and prices | `sales.detailView` | sale page |
| Add, Edit, Delete Item | `sales.detailAdd`, `sales.detailEdit`, `sales.detailDelete`, **each with `sales.detailView`** | sale page |
| Restore Item | Admin or Superadmin, `sales.detailDelete` and `sales.detailView` | sale page |
| Record Payment | `sales.edit` | sale page |
| Delete Payment, Restore Payment | `sales.delete` (Restore: Admin or Superadmin too) | sale page |

  New in this task: the item changes now also need View Sale Details on the server, as the Rights dialog already said (before, Add Sale Detail alone could add an item through the API, though no button showed). `right_required(code, also=(...))` in `app/permissions.py` checks the extra rights, and `flask rights` lists them ("right sales.detailAdd and sales.detailView") and checks they belong to the same module.

### Balances per transaction and per customer (S4-DEV-06)

Everything here comes from the DB Admin's `sales_balances` and `customer_balances` views (S4-DBA-02); every sum is added up in SQL. A Sales sub-menu leads to the two screens, and any Sales right opens both.

- **Per transaction: the Sales list.** The list now reads `sales_balances`, so each sale shows its **Balance** (total less active payments) with its payment status: Unpaid, Partial, Paid, or No items. The summary adds what the matching sales are worth, what was paid and what is still owed ("688,935.47 in all · 665,326.58 paid · 24,608.89 still owed"). "Still owed" adds positive balances only, so an overpaid sale (TR000093) does not hide what others owe.
  - **Payment filter**: any status, Still owing (a balance above 0), Unpaid, Partly paid, Paid, or No items. **Sort** by balance too (largest first).
  - **One customer's sales**: `/sales?customer=C0011` lists only that customer's sales, with a "Show every customer" link. Customer balances and each sale's page ("All their sales") link here.
  - Admins see a deleted sale without a total or balance, and the payment filters leave it out. Their Status and Stamp now share one column, so the list fits a laptop.
  - On tablets the date, salesperson and item count move under the transaction number, customer and total; on phones the balance moves under the total ("Owes 694.98").
- **Per customer: Customer balances** (`/sales/balances`). Every active customer with what they bought (number of sales and total), paid and still owe, **largest balance first** (the DB Admin's order), and how many of their sales still owe something. An overpaid customer says by how much; a customer with nothing owing says "Paid up".
  - **Search** by customer number or name. **Show**: all customers, still owing, paid up, paid more than they bought, or no sales yet. **Sort** by customer, number of sales, total sales, paid or balance. 25 a page.
  - The summary adds up every customer that matches. Each customer with sales opens their sales on the Sales list.
  - `customer_balances` holds its sums as `numeric(12,2)`. If one customer's sales ever add up to more than 9,999,999,999.99, the database refuses the view, and the page says so instead of failing.
- The DB Admin's tester cases (S4-DBA-02, TC-01 to TC-06) can be run on these screens: a new sale starts Unpaid, a part payment makes it Partial, the rest makes it Paid, the customer's row adds up their sales, deleting a payment brings the balance back, and changing items moves it.

## Reports

The Reports tile and sidebar entry open `/reports`. Any one Reports right opens it.

### Reports part 1 (S4-DEV-04)

- **The Reports page** lists the reports the person may run, one card each, in the catalogue's order. A sub-menu on every report leads to the others. (While the Top reports were not built, someone whose rights covered only those was told they would come with part 2; the page still does that for any report added to `CATALOGUE` without a page.)
- **One right per report**, checked on the server: a report opened without its right answers 403, whatever the menu shows (the DBA's TC-01). The table is `CATALOGUE` and `RIGHTS` in `app/reports.py`.

| Report | Address | Right | Database view (S4-DBA-03) |
|---|---|---|---|
| Product Master List | `/reports/product-master` | `reports.productMaster` | `rpt_product_master` |
| Active Employees | `/reports/active-employees` | `reports.activeEmployees` | `rpt_active_employees` |
| All Employees | `/reports/all-employees` | `reports.allEmployees` | `rpt_all_employees` |
| Employee Job History | `/reports/employee-job-history` | `reports.empJobHistory` (salaries: also `hr.jhView`) | `rpt_employee_job_history` |
| Top Customers (S4-DEV-05) | `/reports/top-customers` | `reports.topCustomers` | `rpt_top_customers(from, to, top N)` |
| Top Products (S4-DEV-05) | `/reports/top-products` | `reports.topProducts` | `rpt_top_products(from, to, top N)` |
| Top Sales (S4-DEV-05) | `/reports/top-sales` | `reports.topSales` | `rpt_top_sales(from, to, top N)` |

- **The data is the view's, in the view's order.** Nothing is filtered, totalled or sorted in Python, so the screen and the printout always match the database. Every report is today's data, and the page says when it was run and by whom.
  - **Product Master List**: code, description, unit and today's price (`price_as_of`). A product with no price yet shows a dash (DM0006 in the demo data). Deleted products are left out.
  - **Active Employees**: everyone not deleted and without a separation date, by last name, with gender, birth date, hire date, today's job and department, and the date they started that job. Someone with no job yet says so.
  - **All Employees**: the same plus people who have left, with their separation date and Active or Separated. Deleted employees are in neither report.
  - **Employee Job History**: every job record, grouped by employee (by name), newest first. **Employee** and **Department** filters narrow it to one person, one department (the department of each record), or both; a value the filters do not offer is ignored. Deleted records and deleted employees are left out.
- **Salaries need View Job History too.** View Job History stays the only right that shows salaries (S3-DEV-08): without it the Salary column is left out of the page and the printout, and the page says why. The route is marked `@shows_salary_when_allowed`, so `flask rights` lists it among the pages that add salaries only for `hr.jhView`, and like every signed-in page it is never kept in the browser's cache. The Rights dialog says so beside Employee Job History.
- **Print / Save as PDF** opens the browser's print dialog, where "Save as PDF" is one of the printers. The print layout (`templates/partials/_report_style.html`) leaves out the menus, filters and buttons; keeps "Hope, Inc.", the title, what the report holds, the run line and the filters; shows every column (phones and tablets hide some on screen); repeats the table's header on every page; keeps each employee's job records together; and numbers the pages ("Page 1 of 3", in Chrome and Edge).
- **On phones and tablets** the tables fit the screen: tablets leave out gender and birth date, and phones move the employee number and dates under the name, the department under the job, and the unit under the price.

### Reports part 2: the Top reports (S4-DEV-05)

- **Top Customers**, **Top Products** and **Top Sales** rank customers by the total of their sales, products by what their sale lines earned, and sales by their total, for a period. Each has its own right, checked on the server, and prints or saves as a PDF like part 1. With all seven reports built, `flask rights` now says every right in the catalogue is used by a screen.
- **Choosing the period and Top N.** **From** and **To** (both days included) can each be left empty to leave that end open, so the default is all dates. A reversed range is read the right way round, and a date that is not real is left open with a note. **Top N** is 1 to 100, 10 by default (the DB Admin's default); anything else shows the nearest allowed number and says so. The period and Top N are printed under the title.
- **Every number is the DB Admin's.** The rows are the `rpt_top_*` function's, in its rank order (the DBA's TC-05). The summary line ("Top 10 of 81 customers with sales · 361,528.23 of 688,935.47 (52.5%)") comes from the same function asked for every row, in SQL, so it leaves out exactly what the ranking leaves out: deleted sales, lines, customers and products, and anything worth 0.00 in the period (TC-06, TC-07). Amounts use each sale's own date's prices.
- **The columns.** Top Customers: customer, pay term, number of sales, total, paid and balance. Top Products: product, unit, number of sales, quantity and revenue. Top Sales: transaction, date, customer and salesperson, items, total, balance and payment status (Unpaid, Partial or Paid). A bar under each amount shows its size next to the first one's, on screen and on paper. In Top Sales each transaction number opens its sale for people who may open Sales.
- **Very large totals.** The DB Admin's functions hold totals as `numeric(12,2)`, so a customer or product whose sales in the period add up to more than 9,999,999,999.99 makes the database refuse the report. The page then says so and asks for a shorter period instead of failing. Top Sales is not affected, since no one sale can be that large (S4-DEV-02).
- **On phones** the number of sales moves under the customer, the quantity under the revenue, and the date and customer under the transaction number; tablets leave out pay term, unit, paid, items and balance. Paper shows every column.

## Audit Log (S4-DEV-08)

`/audit-log` lists every entry of `audit_log`: each add, edit, delete and restore in the business tables (written by the DB Admin's triggers) and each rights change (written by the Rights dialog), newest first, 50 a page.

- **Superadmin only**, as the DB Admin's rule says (S4-DBA-04). The page is guarded with `@roles_required("superadmin")`, so Admins and Users get 403 even with the address, and only Superadmins see the sidebar link and the home tile (`can_view_audit_log` in `app/navigation.py`). The log itself cannot be changed: the database refuses any update or delete of `audit_log`.
- **Everything comes from the DB Admin's `search_audit_log()`**: the filters, the order, the Philippine time (`action_at_manila`), the list of changed columns of an edit (`changed_fields`, without the stamp), the page size and the total (`total_count`). `app/auditlog.py` only decides how an entry looks.
- **Filters**: a search over record number, table and person; **Table** (the tables the log has entries for); **Action** (Add, Edit, Delete, Restore); **Done by** (part of an email); **From** and **To**, which are Philippine days (an entry at 11:30 PM belongs to that day). Case does not matter, and a typed `_` or `%` is matched as itself, not as a wildcard (escaped with a backslash, as the DB Admin's notes ask). A value the filters do not offer is ignored; a date that is not real is left open with a note; a reversed range is read the right way round; a page past the end shows the last page.
- **Each entry** shows when, the action, who did it, and the record: "Customer C0001" with its name, "Sale item AK0002 of TR000001", "Job history of E0001" with the job and date, "User right sales.add" with whose right it is. The record links to its own screen (the sale's page, the employee's profile, the product's page, the customer or department list with every status, and so on).
  - **Open an entry** (no script needed, it is a `<details>` element): an edit lists each changed field with its value before and after ("2 changes: Address, Customer name"); an add, delete or restore lists the record's values. Columns get readable names ("Separation date" for `sepdate`).
  - Password and token hashes are never shown, though no audited table holds one (`app_user` and `password_reset_token` are not audited). Values are escaped like everything else on the page.
- On phones the record takes the whole row, with when, who and the action above it.
- Test data: entries for rows that the test scripts removed from the database still show, and their links lead to "not found". The sample data was loaded before the triggers existed, so its records have no ADD entries.

## Email

The app sends email for password resets, for new users added in User Management, and when a superadmin approves a pending account. The link in the approval email also proves the person owns the address. `app/mailer.py` does the sending, using the `SMTP_*` settings in `.env`.

- **Development without a mail account:** leave `SMTP_HOST` empty. Nothing is sent. The email, including its link, is printed in the Flask terminal in a block that starts with "SMTP is not configured".
- **Real email through Gmail:** turn on 2-Step Verification for the sending Gmail account and create an app password in its Google Account settings (search for "app passwords"). Then set these in `.env`:

  ```
  SMTP_HOST=smtp.gmail.com
  SMTP_PORT=587
  SMTP_USERNAME=the sending Gmail address
  SMTP_PASSWORD=the 16-character app password, without spaces
  MAIL_FROM=the same Gmail address
  ```

  Use a dedicated team account, not a personal one. The app password goes only in `.env`, never in the repo or a chat. Port 465 also works (an SSL connection from the start).
- Links in emails always start with `APP_BASE_URL` from `.env`, never with the address the browser used.

## Quick manual test

**Sign in**

1. Get a link for an active account (see above). To use a freshly registered account, approve it first with the helper below.
2. Open the link and set a password. You should land on the landing page with the Sign in box open.
3. Sign in with a wrong password. It should say "Invalid email or password."
4. Sign in with the right one. You should reach `/home` with "Welcome" and your first name.
5. Click Log out, then press the browser's Back button. `/home` must not appear.
6. Open the same link again. It should say "This link has expired."
7. Block the account with the helper below, then reload `/home` while signed in. You should be sent back to the landing page, and signing in should say the account is blocked. Unblock it afterwards.

**Reset password**

1. Click "Forgot your password?" in the Sign in box, enter the email of an active account that has a password, and send. The page should say "If that email has an account, a reset link is on its way."
2. Find the link in the Flask terminal (or in the inbox if SMTP is set up) and open it.
3. Choose a new password. The Sign in box should open.
4. Sign in with the new password. The old password must be refused.
5. Open the same link again. It should say "This link has expired."

**User Management** (use `test_` emails and never block or edit your teammates' accounts)

1. Sign in as a superadmin and click "User Management" on `/home`. The list shows every account, your own row says "(you)", and it has no Block button.
2. Type part of a name in the search box. The list should narrow down.
3. Click Add User and add `test_b@example.com`. A message says the link was emailed, or printed in the terminal. Open the link, set a password, and sign in as that user. The Welcome page has no User Management link, and opening `/users` gives 403.
4. Back as the superadmin, click Edit on the test user and change the name. The list updates, and the email box is read-only.
5. Click Block on the test user and confirm. Signing in as them now says the account is blocked. Click Unblock, and they can sign in again.
6. Add the same email again. It should say "An account with this email already exists."
7. Register a second test account, `test_c@example.com`, from the landing page. As the superadmin, find it in the list (pending accounts come first) and click Approve. A set-password link is emailed to the address, or printed in the terminal without SMTP. Open it, set a password, and sign in.
8. Click Make admin on that account. Signing in as it shows the User Management link, and its list has only users, with no superadmins and no admins, and no Approve or Make admin buttons. Click Remove admin to put it back.
9. Check that Make admin never appears on your own row, on pending accounts or on superadmins.
10. Your own row has no Block button. If every other superadmin were blocked, it would carry a "Last superadmin" tag. Don't block your teammates to see this.
11. Click Rights on a `test_` user. The dialog shows the five modules with nothing ticked. Tick one right and click Save. The page says "Rights saved (1 added)."
12. Open Rights again. Your tick is still there. Click All and Save ("35 added"), then None and Save ("36 removed").
13. In the dialog, tick a module box: all of its actions tick and its counter says, for example, "3 of 3". Untick one action: the module box shows a dash.
14. Read the audit entries back with the helper below. There is one entry per change, and `action_by` is your email, not the database login.
15. Sign in as an admin test account. It can open Rights for a `test_` user, and it never sees admins or superadmins to open theirs.

**Main page and modules** (use a private window for the test user, so you stay signed in as the superadmin in the other one)

1. Sign in as a superadmin. `/home` shows five module tiles ("All N actions") and a User Management tile, and the sidebar lists the same modules.
2. Open Reports. The page lists all seven reports.
3. In the Rights dialog, give a `test_` user two rights: Add Customer and Add Sale. Sign in as that user. `/home` shows only Customer Management and Sales, each "1 of N actions", and the sidebar has no User Management.
4. In the address bar, type `/modules/hr`. You get the "You do not have access to this page" screen.
5. Open `/modules/sales`. It sends you to `/sales`, with New Sale. Open a sale: it has no Add Item, Record Payment or Delete buttons.
6. As the superadmin, take Add Sale away. Reload the test user's `/home`: the Sales tile is gone, and `/sales` gives the "no access" screen.
7. As the test user, open `/users`. It gives the "no access" screen. Open `/api/me/rights`: it shows their rights as JSON.

**Customers**

1. Sign in as a superadmin and click Customer Management. You land on `/customers`. It shows "Showing 1–25 of 82 customers" and a Next link.
2. Type part of a customer name in the search box and press Search. Only matching customers show, and the count changes. Click Clear.
3. Search for `%`. It finds only customers that contain a percent sign (probably none, so you see "No customers match your search."), not everyone.
4. Pick a pay term in the drop-down and search again. Only that pay term shows, and the drop-down keeps your choice.
5. Click the Name header: the list sorts by name and the header shows an arrow. Click again to reverse it. Go to page 2: the sort and the search are kept.
6. Put `?page=999` at the end of the address. The last page shows, with no error.
7. In a private window, sign in as a `test_` user with no Customer right and open `/customers`. You get the "no access" screen. Give that user Add Customer in the Rights dialog and reload. The list opens.

### Test helpers (until the admin screens exist)

Change the email and the value, then run. Use them on test accounts only, never on your teammates' accounts.

```bash
# approve an account without email (the Approve button does this and sends the link; use 'pending' to put it back)
python -c "from app.db import get_connection as g; c=g(); k=c.cursor(); k.execute('update app_user set account_status = %s where lower(email) = lower(%s)', ('active', 'test_a@example.com')); print(k.rowcount, 'row changed'); c.commit(); c.close()"

# block (True) or unblock (False) an account
python -c "from app.db import get_connection as g; c=g(); k=c.cursor(); k.execute('update app_user set is_blocked = %s where lower(email) = lower(%s)', (True, 'test_a@example.com')); print(k.rowcount, 'row changed'); c.commit(); c.close()"

# set the role of an account: 'admin' or 'user' (the Make admin button does this)
python -c "from app.db import get_connection as g; c=g(); k=c.cursor(); k.execute('update app_user set role_code = %s where lower(email) = lower(%s)', ('admin', 'test_b@example.com')); print(k.rowcount, 'row changed'); c.commit(); c.close()"
```

Rows cannot be hard-deleted and `audit_log` cannot be edited, so use obvious `test_` emails and keep test accounts to a minimum.

Show the latest rights entries in `audit_log`:

```bash
python - <<'EOF'
from app.db import get_connection
conn = get_connection(); cur = conn.cursor()
cur.execute("select audit_id, action, record_key, action_by, action_at from audit_log where table_name = 'user_permission' order by audit_id desc limit 10")
for row in cur.fetchall(): print(row)
conn.close()
EOF
```

## API

All endpoints take and return JSON. Every response has `"ok": true` or `"ok": false` with an `"error"` message.

| Endpoint | Body | Success | Errors |
|---|---|---|---|
| `POST /api/register` | `first_name`, `last_name`, `email` | 201 | 400 invalid input, 409 email already registered |
| `POST /api/login` | `email`, `password` | 200 with `redirect` | 400 missing fields, 401 wrong email or password, 403 blocked or not yet approved |
| `POST /api/logout` | none | 200 | none |
| `POST /api/set-password` | `token`, `password`, `confirm_password` | 200 with `redirect` | 400 bad password, passwords differ, or link invalid, used or expired |
| `POST /api/forgot-password` | `email` | 200 with a `message`, the same whether or not the email has an account | 400 invalid email |
| `POST /api/reset-password` | `token`, `password`, `confirm_password` | 200 with `redirect` | 400 bad password, passwords differ, or link invalid, used or expired |
| `GET /api/me/rights` | none | 200 with `role_code`, `all_rights`, `rights` (the codes) and `modules` (held and total per module) | 401 when signed out |

The user management and rights endpoints need an admin or superadmin session. They return 401 when signed out and 403 for any other role. Approve and role changes need a superadmin session, and admins get 403 there too.

| Endpoint | Body | Success | Errors |
|---|---|---|---|
| `GET /api/users` | none | 200 with `users`, each with an `is_self` flag | none |
| `POST /api/users` | `first_name`, `last_name`, `email` | 201 with `user` and `email_configured` | 400 invalid input, 409 email already registered |
| `PATCH /api/users/<id>` | `first_name`, `last_name` | 200 | 400 invalid input, 404 user not found or not yours to manage |
| `POST /api/users/<id>/block` | none | 200 | 400 your own account or the last active superadmin, 404 user not found or not yours to manage |
| `POST /api/users/<id>/unblock` | none | 200 | 404 user not found or not yours to manage |
| `POST /api/users/<id>/approve` | none | 200 with `link_sent`, `email` and `email_configured` | 400 already approved, 404 user not found |
| `GET /api/users/<id>/rights` | none | 200 with `user` and `modules`, each listing its rights with a `granted` flag | 404 user not found or not yours to manage |
| `PUT /api/users/<id>/rights` | `rights`: the full list of right codes the person should hold afterwards | 200 with `granted` and `revoked` counts | 400 not a list of codes or an unknown code, 404 user not found or not yours to manage |
| `POST /api/users/<id>/role` | `role_code`: `admin` or `user` | 200 | 400 invalid role, your own account, a superadmin account, or an account that is not active yet; 404 user not found |

The customer endpoints need a session and the right named in each row. They return 401 when signed out and 403 without the right. `custno` must be 1 to 5 letters or digits, or the answer is 404.

| Endpoint | Body | Success | Errors |
|---|---|---|---|
| `GET /api/customers/<custno>` | none (any Customer right) | 200 with `customer` | 404 not found or deleted |
| `POST /api/customers` | `custno`, `custname`, `address`, `payterm` (Add Customer) | 201 with `customer` | 400 with `errors` per field, 409 number in use or belongs to a deleted customer |
| `PATCH /api/customers/<custno>` | `custname`, `address`, `payterm` (Edit Customer) | 200 with `customer` | 400 with `errors` per field, 404 not found or deleted |
| `DELETE /api/customers/<custno>` | none (Delete Customer) | 200 | 404 not found, 409 already deleted, 409 has active sales (with `detail` saying how many) |
| `POST /api/customers/<custno>/restore` | none (Admin or Superadmin, and Delete Customer) | 200 | 404 not found, 409 already active |

The product endpoints work the same way. `prodcode` must be 1 to 6 letters or digits.

| Endpoint | Body | Success | Errors |
|---|---|---|---|
| `GET /api/products/<prodcode>` | none (any Product right) | 200 with `product` | 404 not found or deleted |
| `POST /api/products` | `prodcode`, `description`, `unit` (Add Product) | 201 with `product` | 400 with `errors` per field, 409 code in use or belongs to a deleted product |
| `PATCH /api/products/<prodcode>` | `description`, `unit` (Edit Product) | 200 with `product` | 400 with `errors` per field, 404 not found or deleted |
| `DELETE /api/products/<prodcode>` | none (Delete Product) | 200 | 404 not found, 409 already deleted, 409 has active sale lines or prices (with `detail` saying how many of each) |
| `POST /api/products/<prodcode>/restore` | none (Admin or Superadmin, and Delete Product) | 200 | 404 not found, 409 already active |

A price is named by its product and date in the address, for example `/api/prices/DM0007/2026-07-01`. Viewing needs any Product right.

| Endpoint | Body | Success | Errors |
|---|---|---|---|
| `GET /api/prices/<prodcode>/<effdate>` | none | 200 with `price` (`unitprice` as text with 2 decimals) | 404 not found or deleted |
| `POST /api/prices` | `prodcode`, `effdate` (YYYY-MM-DD), `unitprice` (Add Price) | 201 with `price` | 400 with `errors` per field, 409 date taken (active or deleted price), product deleted, or existing sales would take the price |
| `PATCH /api/prices/<prodcode>/<effdate>` | `effdate`, `unitprice` (Edit Price) | 200 with `price` | 400 with `errors`, 404, 409 date taken, used by sales, or the new date would re-price sales |
| `DELETE /api/prices/<prodcode>/<effdate>` | none (Delete Price) | 200 | 404, 409 already deleted, 409 used by sales (with `detail`) |
| `POST /api/prices/<prodcode>/<effdate>/restore` | none (Admin or Superadmin, and Delete Price) | 200 | 404, 409 already active, product deleted, or would re-price sales (with `detail`) |

The Human Resources endpoints work the same way. Loading one record needs any HR right. `deptcode` must be 1 to 3 letters or digits, `jobcode` 1 to 4 and `empno` 1 to 5, or the answer is 404. A job record is named by its employee, job and date in the address, for example `/api/job-history/E0001/DJ02/2026-07-01`; anything that answers with a salary needs View Job History.

| Endpoint | Body | Success | Errors |
|---|---|---|---|
| `GET /api/departments/<deptcode>` | none | 200 with `department` | 404 not found or deleted |
| `POST /api/departments` | `deptcode`, `deptname` (Add Department) | 201 with `department` | 400 with `errors` per field, 409 code in use or belongs to a deleted department |
| `PATCH /api/departments/<deptcode>` | `deptname` (Edit Department) | 200 with `department` | 400 with `errors`, 404 not found or deleted |
| `DELETE /api/departments/<deptcode>` | none (Delete Department) | 200 | 404, 409 already deleted, 409 used by active job history (with `detail`) |
| `POST /api/departments/<deptcode>/restore` | none (Admin or Superadmin, and Delete Department) | 200 | 404, 409 already active |
| `GET /api/jobs/<jobcode>` | none | 200 with `job` | 404 not found or deleted |
| `POST /api/jobs` | `jobcode`, `jobdesc` (Add Job) | 201 with `job` | 400 with `errors` per field, 409 code in use or belongs to a deleted job |
| `PATCH /api/jobs/<jobcode>` | `jobdesc` (Edit Job) | 200 with `job` | 400 with `errors`, 404 not found or deleted |
| `DELETE /api/jobs/<jobcode>` | none (Delete Job) | 200 | 404, 409 already deleted, 409 used by active job history (with `detail`) |
| `POST /api/jobs/<jobcode>/restore` | none (Admin or Superadmin, and Delete Job) | 200 | 404, 409 already active |
| `GET /api/employees/<empno>` | none | 200 with `employee` (dates as YYYY-MM-DD, no salary) | 404 not found or deleted |
| `POST /api/employees` | `empno`, `lastname`, `firstname`, `gender`, `birthdate`, `hiredate` (Add Employee) | 201 with `employee` | 400 with `errors` per field, 409 number in use or belongs to a deleted employee |
| `PATCH /api/employees/<empno>` | `lastname`, `firstname`, `gender`, `birthdate`, `hiredate`, and optionally `sepdate` (empty or null clears it, left out keeps it) (Edit Employee) | 200 with `employee` | 400 with `errors` (a hire date after the separation date or the first job record, or a separation date before the hire date, the last job change or the last sale), 404 not found or deleted |
| `DELETE /api/employees/<empno>` | none (Delete Employee) | 200 | 404, 409 already deleted, 409 job history, sales or an account still point to them (with `detail`) |
| `POST /api/employees/<empno>/restore` | none (Admin or Superadmin, and Delete Employee) | 200 | 404, 409 already active |
| `GET /api/job-history/<empno>/<jobcode>/<effdate>` | none (View Job History) | 200 with `record` (names, salary as text with 2 decimals) | 404 not found or deleted |
| `POST /api/job-history` | `empno`, `jobcode`, `deptcode`, `effdate`, `salary` (Add Job History) | 201 with `record` | 400 with `errors` per field, 409 date taken or a deleted record with this job and date, 409 employee deleted |
| `PATCH /api/job-history/<empno>/<jobcode>/<effdate>` | `jobcode`, `deptcode`, `effdate`, `salary` (Edit Job History) | 200 with `record` | 400 with `errors`, 404, 409 date taken |
| `DELETE /api/job-history/<empno>/<jobcode>/<effdate>` | none (Delete Job History) | 200 | 404, 409 already deleted |
| `POST /api/job-history/<empno>/<jobcode>/<effdate>/restore` | none (Admin or Superadmin, and Delete Job History) | 200 | 404, 409 already active, or refused with `detail` (date taken, employee, job or department deleted, outside the hire and separation dates) |

The sales endpoints need a session and the right named in each row, like the others.

| Endpoint | Body | Success | Errors |
|---|---|---|---|
| `POST /api/sales` | `salesdate`, `custno`, `empno` (Add Sale) | 201 with `sale` (`transno`, the number it was given) | 400 with `errors` per field (a future date, a customer or employee not active, a salesperson not employed on the date), 409 when TR999999 is taken |
| `GET /api/sales/<transno>/items/<prodcode>` | none (View Sale Details) | 200 with `item` (`description`, `unit`, and `quantity`, `unitprice`, `amount` as text with 2 decimals) | 404 not found, deleted, or on a deleted sale |
| `POST /api/sales/<transno>/items` | `prodcode`, `quantity` (Add Sale Detail) | 201 with `item` | 400 with `errors` per field (a product not active or without a price on the sale's date, a bad quantity, a fraction of a piece, more than 9,999,999,999.99), 404 sale not found, 409 product already on the sale or a deleted line for it, 409 sale deleted |
| `PATCH /api/sales/<transno>/items/<prodcode>` | `quantity` (Edit Sale Detail) | 200 with `item` | 400 with `errors`, 404, 409 sale deleted |
| `DELETE /api/sales/<transno>/items/<prodcode>` | none (Delete Sale Detail) | 200 | 404, 409 already deleted, 409 sale deleted (with `detail`) |
| `POST /api/sales/<transno>/items/<prodcode>/restore` | none (Admin or Superadmin, and Delete Sale Detail) | 200 | 404, 409 already active, or refused with `detail` (product deleted, no price on the sale's date any more, more than 9,999,999,999.99, sale deleted) |
| `POST /api/sales/<transno>/payments` | `paydate`, `amount` (Edit Sale) | 201 with `payment` (`orno`, the number it was given) and `balance`, what is left | 400 with `errors` per field (a date before the sale or in the future, an amount over the balance), 404 sale not found, 409 no items, fully paid, sale deleted, or OR999999 taken |
| `DELETE /api/sales/<transno>/payments/<orno>` | none (Delete Sale) | 200 | 404 (also for a payment of another sale), 409 already deleted, 409 sale deleted (with `detail`) |
| `DELETE /api/sales/<transno>` | none (Delete Sale) | 200 | 404, 409 already deleted, 409 still has active items or payments (with the database's `detail`) |
| `POST /api/sales/<transno>/restore` | none (Admin or Superadmin, and Delete Sale) | 200 | 404, 409 already active, or refused with `detail` (customer or salesperson deleted, salesperson not working here on the sale's date) |
| `POST /api/sales/<transno>/payments/<orno>/restore` | none (Admin or Superadmin, and Delete Sale) | 200 | 404, 409 already active, or refused with `detail` (the sale is paid without it, or the balance is now less than it) |

Any endpoint can also return 500 for a database or server error. The details are in the Flask log.

Wrong email, wrong password and an account with no password yet all give the same 401 message on purpose. A blocked or pending account is only named as such after the correct password is entered.

Passwords must be at least 8 characters and at most 72 bytes (bcrypt ignores anything longer; accented letters and symbols can take more than one byte). Names are limited to 50 characters and the email to 100. The email is stored in lowercase.

## For developers

| File | What it does |
|---|---|
| `app/routes/auth.py` | register, login, logout and set-password routes, and their database queries |
| `app/routes/password_reset.py` | forgot-password and reset-password routes, and their database queries |
| `app/routes/users.py` | the User Management page and API (list, add, edit, block, approve, roles), and their database queries |
| `app/routes/rights.py` | the Rights dialog's API |
| `app/rights.py` | the rights queries, and the save that also writes the audit entries |
| `app/audit.py` | the name sent to the database's audit trail |
| `app/navigation.py` | which modules a person may open, with their rights in each. The sidebar, the tiles and the server check all use it |
| `app/routes/modules.py` | the module placeholder pages and `GET /api/me/rights` |
| `app/customers.py`, `app/routes/customers.py` | the customer list, form, delete and restore |
| `app/products.py`, `app/routes/products.py` | the product list, product page, form, delete and restore |
| `app/prices.py`, `app/routes/prices.py` | price history and the lock on prices that sales used |
| `app/employees.py`, `app/jobhistory.py`, `app/departments.py`, `app/jobs.py`, `app/routes/hr.py` | employees, job history, departments and jobs: the Human Resources screens |
| `app/sales.py`, `app/routes/sales.py`, `app/templates/sales.html`, `app/static/js/sales.js` | the sales list and New Sale |
| `app/saleitems.py`, `app/templates/sale.html`, `app/static/js/saleitems.js` | the sale page and its items; the routes are in `app/routes/sales.py` |
| `app/payments.py`, `app/static/js/sale.js` | payments on the sale page; `sale.js` also shows the note a save leaves on that page |
| `app/balances.py`, `app/templates/customer_balances.html`, `partials/_sales_nav.html`, `partials/_pay_chip.html` | Customer balances, the Sales sub-menu and the payment status chip; the balance on the Sales list is in `app/sales.py` |
| `app/auditlog.py`, `app/routes/auditlog.py`, `app/templates/audit_log.html` | the Audit Log for the Superadmin |
| `app/reports.py`, `app/routes/reports.py`, `app/templates/reports.html`, `report_*.html`, `partials/_report_*.html`, `app/static/js/reports.js` | the Reports page and all seven reports (the Top reports share `report_top.html`), with their print layout |
| `app/cli.py` | `flask --app app rights`, the check that every action is guarded by the right right |
| `app/db.py` | the database connection. During a web request every caller shares one connection, so a page with several queries connects once |
| `app/customers.py` | the customer list query: search, filter, sort and paging |
| `app/routes/customers.py`, `app/templates/customers.html` | the Customers screen |
| `app/security.py` | bcrypt hashing, token hashing, the session, `current_user()` and `@login_required` |
| `app/permissions.py` | `@roles_required(...)`, `@right_required(...)`, `@module_required(...)`, `@checks_module_inside(...)`, `has_right()`, `has_module_access()`, `action_flags()`, and which roles may manage which |
| `app/mailer.py` | sends plain-text email through SMTP, or prints it when SMTP is not set up |
| `app/templates/users.html`, `app/static/js/users.js` | the User Management page and its script |
| `app/templates/set_password.html`, `forgot_password.html`, `reset_password.html` | the pages for the three link and form flows |
| `app/templates/partials/_auth_page_style.html` | the centered layout those three pages share |
| `app/templates/home.html`, `module.html`, `403.html` | the main page, the module placeholder page and the "no access" page |
| `app/templates/employees.html`, `employee.html`, `job_history.html`, `departments.html`, `jobs.html` | the Human Resources screens: the employee list, the profile, job history, departments and jobs |
| `app/templates/partials/_sidebar.html`, `_app_shell_style.html` | the sidebar and the layout of the signed-in screens |

To protect a page, add `@login_required` under the route. To limit it to some roles, use `@roles_required` instead, which also checks that the person is signed in. Signed-out visitors are sent to the landing page, other roles get 403, and `/api/` routes return 401 or 403 as JSON. The check runs on the server, so hiding a button is never the only protection.

```python
from app.permissions import roles_required
from app.security import current_user, login_required

@main_bp.route("/example")
@login_required
def example():
    user = current_user()  # dict with user_id, email, first_name, last_name, role_code
    ...

@main_bp.route("/reports")
@roles_required("admin", "superadmin")
def reports():
    ...
```

### Rights for each action (S2-DEV-08)

Each screen has one table that says which right each action needs, and both the buttons and the server checks read it, so they can never disagree:

| Screen | Table | Add | Edit | Delete (and Restore) |
|---|---|---|---|---|
| Customers | `RIGHTS` in `app/customers.py` | `customers.add` | `customers.edit` | `customers.delete` |
| Products | `RIGHTS` in `app/products.py` | `products.add` | `products.edit` | `products.delete` |
| Price history | `RIGHTS` in `app/prices.py` | `products.priceAdd` | `products.priceEdit` | `products.priceDelete` |
| Departments | `RIGHTS` in `app/departments.py` | `hr.deptAdd` | `hr.deptEdit` | `hr.deptDelete` |
| Jobs | `RIGHTS` in `app/jobs.py` | `hr.jobAdd` | `hr.jobEdit` | `hr.jobDelete` |
| Employees | `RIGHTS` in `app/employees.py` | `hr.empAdd` | `hr.empEdit` | `hr.empDelete` |
| Job history (opening it: `hr.jhView`) | `RIGHTS` in `app/jobhistory.py` | `hr.jhAdd` | `hr.jhEdit` | `hr.jhDelete` |
| Sales | `RIGHTS` in `app/sales.py` | `sales.add` | no screen (`sales.edit` records payments) | `sales.delete` |
| Sale items (seeing them: `sales.detailView`) | `RIGHTS` in `app/saleitems.py` | `sales.detailAdd` | `sales.detailEdit` | `sales.detailDelete` |
| Payments | `RIGHTS` in `app/payments.py` | `sales.edit` (Record Payment) | none: a payment is deleted and recorded again | `sales.delete` |

Reports only read, so each has one right to open it: `RIGHTS` in `app/reports.py` (see Reports above).

- Routes check with `@right_required(RIGHTS["add"])`, never with a typed code.
- Pages pass `**action_flags(granted, RIGHTS, see_deleted)` to the template, which gives `can_add`, `can_edit`, `can_delete` and `can_restore`. Restore also needs Admin or Superadmin, because only they see deleted records. An action not in the table yet (a screen still being built) is simply off.
- Opening a module's screens takes any one right of that module, as the guide's rights catalogue has no "view" rights.
- When a new screen is built, give it a `RIGHTS` table the same way, add the table to `screen_rights()` in `app/cli.py`, and add its addresses to `MODULE_PATHS` there.

**Check it with one command.** `flask --app app rights` lists every route and what it needs (sign-in, role, module or right), then fails with exit code 1 if:

- a route that changes data (POST, PUT, PATCH, DELETE) checks no role or right, apart from the sign-in and password routes, which are public on purpose,
- a route checks a right that is not in the `permission` table,
- a right in a built screen's `RIGHTS` table is not checked by any route,
- a route under a module's addresses (`/customers`, `/products`, `/prices`, `/hr`, `/sales`, `/reports` and their `/api/` addresses) checks a right from another module,
- a route marked `@shows_salary` does not check View Job History (S3-DEV-08).

It also lists the routes that show salaries, and the rights no screen uses yet, which doubles as a list of the screens still to build.

Run it before opening a pull request that adds or changes routes. A page that checks its module inside its own code (the list pages do, to reuse the result for the sidebar) is marked with `@checks_module_inside("customer")` under `@login_required`, so the command can see the check. That decorator only labels the page: the page must still call `module_access()` and `abort(403)`.

Role checks only decide who can open a page. To check an individual right, use `@right_required` for a route, or `has_right(...)` in code. Superadmins always pass, and the codes are the ones in the Rights dialog, such as `customers.add` or `reports.topSales`. Hide buttons the person cannot use, but the server check is the protection. To guard a whole module, use `@module_required("hr")`: one right in the module is enough. The module codes are `customer`, `product`, `hr`, `sales` and `reports`.

```python
from app.permissions import has_right, right_required

@main_bp.route("/customers/new")
@right_required("customers.add")
def new_customer():
    ...
```

**Database connections.** Call `get_connection()` and keep the usual pattern: `conn = get_connection()`, then `with conn, conn.cursor() as cur:`, then `conn.close()` in a `finally`. During a web request every caller shares one connection. `close()` does nothing then, and the app closes it when the request ends, which keeps pages with several queries fast. In scripts and the shell each call opens its own.

Not built yet: an Edit Sale screen (no task asks for one), a separate "verify your email" step before approval (the link emailed on approval already proves ownership of the address), and lockout after repeated failed sign-ins.

Known limits: resetting a password does not sign out sessions that are already open elsewhere. They end after 8 hours, or as soon as the account is blocked. The User Management list has no paging, and Edit User cannot change an email. Superadmin accounts come from the database seed and cannot be created or demoted on the screen. Only rights changes tell the database who is acting. The stamp of other writes (add, edit, block, approve, roles) still records the database login. An Admin can grant any right, including ones they do not hold themselves. The sidebar is on the main page and the module pages only, not yet on the User Management page.

## Troubleshooting

| Problem | Likely cause and fix |
|---|---|
| `ModuleNotFoundError: No module named 'psycopg2'` or `'bcrypt'` | The virtual environment is not active, or the packages are not installed. Activate `.venv`, then run `python -m pip install -r requirements.txt`. |
| `DATABASE_URL is missing` | There is no `.env` file. Copy `.env.example` to `.env` and fill it in. |
| `SECRET_KEY is missing` | Add `SECRET_KEY=...` to `.env` (setup step 4). |
| `404 Not Found` on `/api/login` or `/api/register` | The auth blueprint is not loaded. `flask --app app routes` should list the `auth.*`, `reset.*` and `users.*` routes. |
| A form shows "Could not reach the server" | The browser got no JSON reply. Open the page from the Flask address (http://127.0.0.1:5000) and check the Flask terminal for the request and any traceback. |
| Register shows "Server error" and the log mentions `role_code` | The roles are not seeded. Pull the latest code and run `python db/migrate.py up`. |
| The script says "No matching accounts without a password" | The account must be `active`, not blocked, have no password yet, and match the role filter. Use `--role all` for non-superadmins. |
| The link starts with `http://localhost:3000` | `APP_BASE_URL` is missing from `.env` (setup step 5). |
| "This link has expired" on `/set-password` or `/reset-password` | The link was already used, has expired, or was copied incompletely. Issue or request a new one. |
| Sign in says "Invalid email or password" for a new account | The account has no password yet. Use the set-password link. |
| Forgot password says a link is on its way, but none appears | Only active, unblocked accounts that already have a password get a link, and only one email per minute. With `SMTP_HOST` empty, look in the Flask terminal. |
| No email arrives with SMTP set up | The Flask terminal shows "Could not send email" and the reason. With Gmail, use the app password (not the normal password), keep 2-Step Verification on, and check `SMTP_HOST` and `SMTP_PORT`. |
| There is no User Management link on `/home`, or `/users` gives 403 | Only admins and superadmins can use it. Check the account's role. |
| An Admin cannot see a person who exists | Admins only see accounts with the role `user`. Sign in as a superadmin to see everyone. |
| Add User or Approve says the link was printed in the terminal | `SMTP_HOST` is empty, so no email was sent. Copy the link from the Flask terminal, or set up SMTP (see Email). |
| There is no Approve or Make admin button | Only superadmins see them. Approve appears on pending accounts only. Make admin appears on active users, never on your own row, on pending accounts or on superadmins. |
| Approve worked, but the person got no email | Check the spam folder, and the Flask terminal for "Could not send email". If the address was mistyped at registration, no email can arrive. |
| There is no Rights button | Only admins and superadmins see it. It never shows on superadmin rows, and an Admin only sees users. |
| Saving rights says "Server error" | Check the Flask terminal for the reason. Nothing is saved when the audit entry cannot be written. |
| A module is missing from the main page, or its page says "You do not have access" | The person holds no right in that module. Set one in the Rights dialog. Superadmins always see every module. |
| The main page says "You do not have access to any modules yet" | The person has no rights yet. An admin or superadmin sets them in the Rights dialog. |
| Pages are slow | Each web request opens one database connection, and a distant database makes that slow. Check the region in `DATABASE_URL`: a project in Singapore (`ap-southeast-1`) is the nearest to the Philippines. |
| The customer list is empty, but customers exist | Only active (not deleted) customers show. Check the search box and the pay-terms filter, and click Clear. |
| Searching for `%` or `_` finds almost nothing | That is on purpose: those characters are searched as plain text, not as wildcards. |
