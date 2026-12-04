# Sprint 2 Test Data Assumptions: Customer, Product and Price History

**Status:** written by the DB Admin before the Sprint 2 test cases exist. Testers can follow this as it is. If a test needs data that is not listed here, ask the DB Admin to add it.

**Applies to:** S2-TST-01 (customer), S2-TST-02 (product and price history), S2-TST-03 (soft delete and restore), S2-TST-04 (rights), S2-TST-05 (regression).

---

## 1. What data exists

| Part | What it is |
|---|---|
| **Sample data** | The original HOPE sample data: 82 customers (`C0001` to `C0082`), 57 products (letters plus 4 digits, like `NB0005`), and 79 price rows dated 2010 to 2011. Nothing in it is deleted. |
| **Demo data** (S2-DBA-05) | 8 fictional customers (`D0001` to `D0008`), 8 fictional products (`DM0001` to `DM0008`) and 11 price rows. It covers the cases the sample data cannot show. |

## 2. Starting counts

These are the numbers the tabs should show **before anyone changes anything**.

| | Active | Inactive | All |
|---|---|---|---|
| Customers | 89 | 1 | 90 |
| Products | 64 | 1 | 65 |
| Price rows | 89 | 1 | 90 |

- **Admin and Superadmin** see all rows, shaded for the inactive ones, with the Status and Stamp columns and the Active / Inactive / All tabs.
- **User** sees active rows only, with no Status or Stamp columns (guide 3.3).
- Active customers by payment terms: `45D` 32, `30D` 31, `COD` 26.
- Active products by unit: `ea` 38, `pc` 23, `pkg` 1, `mtr` 1, `ltr` 1.

## 3. Which record to use for which test

### Customer tests

| Test | Use | Expected |
|---|---|---|
| Deleted row is visible to Admin only | `D0004` Umbrella Corp | Admin sees it as Inactive (shaded). User does not see it. |
| Restore | `D0004` | Becomes Active. The stamp starts with `RESTORE`. |
| Delete succeeds | `D0001`, `D0002`, `D0003`, `D0005` (spares), or `C0020` Eugene Whitaker | The row becomes Inactive. The stamp starts with `DELETE`. |
| Delete blocked, several sales | `C0001` (3 sales) | Refused: "3 active sale(s) still exist for this customer." |
| Delete blocked, one sale | `C0015` (1 sale) | Refused: "1 active sale(s) still exist for this customer." |
| Longest allowed values | `D0008` Maximum Length Corp. (name 20 characters, address 50) | Shows in full. A 21-character name or 51-character address must be refused. |
| Payment terms | Any customer | Only `COD`, `30D` and `45D` can be chosen |

### Product tests

| Test | Use | Expected |
|---|---|---|
| Deleted row is visible to Admin only | `DM0004` Safety Gloves XL | Admin sees it as Inactive. User does not. |
| Restore | `DM0004` | Becomes Active |
| Delete succeeds | `DM0006` Packing Tape Roll (no price, no sales) | The row becomes Inactive |
| Delete blocked by a price only | `DM0002` Steel Bracket Heavy, or `PF0002` | Refused: "0 active sale line(s) and 1 active price(s) still exist for this product." |
| Delete blocked by sale lines | `NB0005` (26 sale lines, 1 price) | Refused: "26 active sale line(s) and 1 active price(s) still exist for this product." |
| Delete works after the price is deleted | `DM0008` | Delete its one price first, then the product. Both succeed. |
| Units | `DM0003` ltr, `DM0004` pkg, `DM0005` mtr, `DM0006` ea, `DM0001` pc | Only `pc`, `ea`, `mtr`, `pkg` and `ltr` can be chosen |
| Longest description | `DM0008` (30 characters) | Shows in full |

### Price history tests

| Product | Prices | Current price |
|---|---|---|
| `DM0001` Industrial Widget A | 12.50 from 2026-01-01, 13.75 from 2026-06-01, **14.50 from 2027-01-01 (future)** | **13.75** until 2027-01-01, then 14.50 |
| `DM0007` Price Test Item | 10.00 from 2026-01-01, 11.00 from 2026-04-01, 12.00 from 2026-07-01, and a **deleted** 99.00 dated 2026-11-01 | **12.00**. The deleted 99.00 shows only under the Inactive tab. |
| `DM0006`, `DM0004` | No price | A dash |
| `AM0001` | 36.45 from 2010-05-15, 38.27 from 2010-08-16 | 38.27. On 2010-07-01 it was 36.45. |
| `PF0006` | 7.50 from 2010-05-15, 6.82 from 2010-08-16 | 6.82 (the price went down) |
| `PS0001` | 3,200.00 from 2010-12-01 | 3,200.00 (the highest price in the sample) |

### Search tests

| Search for | Customers (active) | Notes |
|---|---|---|
| `acme` | 1 | `D0001` |
| `inc` and `INC` | 10 | Capitals must not matter |
| `san diego` | 3 | Matches the address |
| `%` | **1** | Only `100% Fresh Foods`. If it returns almost every row, the app treats `%` as a wildcard, which is a bug. |
| `_` | **1** | Only `A_B Trading Co`. Many rows means a bug. |
| `zzzz` | 0 | The empty result message |
| `D000` | 7 for a User, 8 for an Admin (All tab) | `D0004` is inactive |

| Search for | Products (active) |
|---|---|
| `1tb` | 2 |
| `usb` | 1 |
| `widget` | 1 |
| `price` | 1 |
| `zzzz` | 0 |

These counts assume the search covers customer number, name and address, and product code and description. If the Developers search other columns, the counts change, so check with them.

## 4. Assumptions to follow

1. **Starting state.** Tests begin from the counts in section 2. If a count is different, someone changed the data. Ask the DB Admin before reporting a bug.
2. **Leave things as you found them.** After a delete test, restore the record. After a restore test, delete it again.
3. **Nothing can be removed from the database.** Deleting only hides a row. Anything a Tester creates stays forever, so create as little as possible, and start the name of test records with `TEST` (for example a customer called `TEST Customer 1`).
4. **Most sample data cannot be deleted.** Only `C0020` among the sample customers can be, and none of the sample products. Use the demo rows above for delete success tests.
5. **"Today" is Philippine time.** `DM0001` has a price dated 2027-01-01. Until that date its current price is 13.75. After it, the expected value becomes 14.50.
6. **The sample prices are old** (2010 and 2011). For those products, the current price is the last price listed.
7. **Who changed a record.** The stamp of an untouched demo row says `system`. After a Tester changes a record, the stamp shows that tester's email.
8. **Test accounts.** Use a Superadmin or Admin account to see everything. For rights tests (S2-TST-04), create a User, approve it, set its password, and tick only the right under test in the Rights dialog.
9. **Error messages.** A blocked delete must show a reason in plain words. A silent failure is a bug.
10. **Not covered yet.** Sales, payments and HR have their own test data in later sprints.

## 5. Ask for more

If a test needs a case that is not listed (for example a customer with a very long address, a product with ten prices, or a second inactive record), tell the DB Admin what the case is and why. A small addition can be made.
