# Release Checklist and Demo Script

**Date:** December 8, 2026  **Scrum Master:** Russ Brian B. Vestil

## 1. Release Checklist

**Code and repo**
- [x] All planned PRs are merged into `main`
- [x] No open PRs with unreviewed changes
- [x] `.env` is not in the repo, and `.env.example` has placeholders only
- [x] README explains how to get and run the project

**Database**
- [x] Database rebuilds from the migrations (S4-DBA-06)
- [x] Demo data is loaded for customer, product, price history and HR
- [x] Backup and restore script works

**Quality**
- [x] Final test sign-off report is done (S4-TST-06)
- [x] End-to-end test passes (S4-TST-04)
- [x] Known issues are listed below

**Team**
- [x] Final peer evaluations are collected (S4-SM-04)
- [x] Final report is written (S4-SM-05)
- [x] Every task in the Task Plan has a merged PR link

**Known issues:** Developer and DB Admin work is complete. Tester Sprint 3 and Sprint 4 tasks (test cases, regression, end-to-end test, sign-off) and UI/UX Designer Sprint 2 to Sprint 4 tasks have no PRs yet. Update this list after the final merge.

## 2. Demo Script (about 10 minutes)

Before the demo, confirm each feature below is merged. Skip any that is not.

| # | Step | What to show | Presenter |
|---|---|---|---|
| 1 | Register | New user registers and starts as pending | Reinz Dumalag |
| 2 | Approve | Superadmin approves the user and assigns rights | Reinz Dumalag |
| 3 | Login | User logs in, and the main page shows modules by rights | Reinz Dumalag |
| 4 | Customer | Search, create, edit, soft delete and restore | Reinz Dumalag |
| 5 | Product and price | Add a product and a price with an effective date | Reinz Dumalag |
| 6 | Human Resources | Employee list, job history and the profile timeline | Reinz Dumalag |
| 7 | Sales | Create a sale with line items, with the price filled in by date | Reinz Dumalag |
| 8 | Payment | Record a payment and show the balance | Nathaniel Ong |
| 9 | Reports | Run the reports with a date range and Top N, then Print or Save as PDF | Nathaniel Ong |
| 10 | Audit log | Superadmin views the audit log | Nathaniel Ong |
| 11 | Process | Show the board, PRs, and the burndown | Russ Brian Vestil |

**Backup plan:** keep screenshots of each step in case the live demo fails.
