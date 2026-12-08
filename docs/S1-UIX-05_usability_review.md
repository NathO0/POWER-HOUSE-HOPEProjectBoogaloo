# HOPE ERP Usability Review — S1-UIX-05

**Sprint 1 built screens: findings and prioritized fix list**

| | |
|---|---|
| Project | POWER-HOUSE HOPE Project — Hope, Inc. ERP |
| Task | S1-UIX-05 · Usability review of built screens and fix list |
| Prepared by | UI/UX Designer (Sprint 1 team) |
| Date | November 14, 2026 |
| Evidence | 4 rendered screens, 4 template and script files |

> File-name note: this review was written against `app/templates/main.html`, which has since been renamed to `app/templates/home.html` on `main`. All other referenced files (`app/templates/users.html`, `app/templates/module.html`, `app/static/js/users.js`) are unchanged. The four evidence screenshots referenced below as figures live in `docs/` next to this file; the PDF and DOCX versions of this review are part of the task deliverables.

## 1. Executive Summary

The question behind this review was whether the user experience and user interface work in Sprint 1 of the POWER-HOUSE HOPE project is okay. The short answer: the design system and interaction patterns are solid and ready to carry into Sprint 2, but four high-severity issues need fixing before the built screens are shown to real users. This review covers the four screens built so far — the Dashboard, the User Management list, the Rights dialog and the Module page — through rendered screenshots and a walk-through of the template and script files that generate them.

The strengths are real. The interface renders actions from server-side permission flags, so no user ever sees a button the server would reject. The visual language — dark green sidebar, teal accent, card grid, colour-coded status chips — is consistent across screens and matches the hi-fi direction the sprint plan describes. Dialogs close on Escape and overlay clicks, focus the first field, and confirm destructive actions. Loading, empty and zero-rights states all exist.

The weaknesses are concentrated in scalability and honesty of affordances. The User Management list has no search, filter, sort or pagination and already scrolls through more than thirty rows; the Actions column wraps two to three stacked buttons per row; permission chips on the Module page look like buttons but do nothing; and one developer-facing sentence leaks onto a user screen. In total the review records 14 findings: 4 High, 7 Medium and 3 Low, each with a recommended fix. All fixes are small (each is an S or M effort) and fit inside one bug-fix pull request per screen during week 2 of Sprint 1. The verdict is a conditional pass: land the fix list, then re-run this review as a short retest before Sprint 2 module screens start.

## 2. Review Goals, Scope and Method

This document is the deliverable for sprint task S1-UIX-05, "Usability review of built screens and fix list". The task exists so that usability problems are caught by the UI/UX role before testers (S1-TST-01 to S1-TST-06) exercise the same screens, and so that fixes are tracked like every other piece of work in the sprint plan — one planned pull request per task.

**Scope.** Four built screens were reviewed: the Dashboard (screenshot `02-dashboard-sa.png`), the User Management list (`03-users.png`), the Rights dialog (`04-rights.png`) and the Module page (`05-module.png`). Because the rendered screenshots alone cannot explain why an interface behaves a certain way, the review also walked through the files that produce them: `app/templates/users.html`, `app/templates/module.html`, `app/templates/main.html` (now `home.html`) and `app/static/js/users.js`. Sprint 2 working screens (customer list, forms) do not exist yet and are out of scope; the landing and authentication forms were not part of the screenshot evidence set; security behaviour is covered by the permission-matrix test tasks and was not re-tested here.

**Method.** Each screen was evaluated heuristically (visibility of system status, match between system and the real world, user control, consistency, error prevention, recognition over recall, flexibility, aesthetic minimalism, help for errors, and help documentation), and every screen was additionally checked against the acceptance criteria of the sprint tasks that built it (S1-DEV-05 for the user list and forms, S1-DEV-06 for role changes, S1-DEV-07 for the rights dialog and module page). Every finding carries a severity — High, Medium or Low (definitions in Appendix A) — a concrete recommended fix, and an effort estimate of Small (S, under half a day) or Medium (M, about one day).

## 3. What Is Working Well

**Permission-driven rendering is correct and consistently applied.** The server decides per account which actions exist (the `can_approve`, `can_rights`, `can_edit`, `can_send_link`, `can_block` and `can_unblock` flags), and the front end only draws those buttons (`users.js`, `actionButtons`). The same principle governs navigation: the Dashboard builds one card per module the role can reach, and the User Management card appears only for admins. This matches the sprint requirement that rights are checked before any screen opens, and it means the UI never promises an action the server would refuse.

**The visual language is consistent.** The dark green sidebar with the teal active state, the card grid on the Dashboard, the panel styling on inner pages and the pill-shaped status chips all read as one system. Typography and spacing are even, the role badge (superadmin) in the sidebar footer gives instant context, and the colour coding of statuses — green Active, amber Pending, red Blocked — is applied the same way in every list.

**Status communication is strong.** The Password column distinguishes "Set" from a pending "Not set" chip, the Approve button appears only on accounts that actually need approval, and pending accounts surface the approve action directly in the row instead of hiding it behind a detail page. This is exactly the recognition-over-recall behaviour a permission admin needs.

**Dialog hygiene is good.** All modals declare `role="dialog"` and `aria-modal`, label themselves for screen readers, close on Escape and on overlay clicks, and focus the first input when opened (`users.js`, `openModal`). Blocking an account — the one destructive action — asks for confirmation. Form notes use `role="status"` so update text is announced.

**Empty and loading states exist.** The user table shows "Loading accounts..." while fetching and "No accounts to show." when empty; a user with no rights gets a plain-language "No modules yet" box that tells them what to do next. These states are often forgotten in sprint work and they were not forgotten here.

## 4. Findings by Screen

Fourteen findings were recorded across the four screens, ordered below by screen rather than by severity; Section 5 re-orders them into the prioritized fix list. Each finding states where the evidence lives — a line-level reference into the code for anything behavioural, or the screenshot for anything visual.

### 4.1 Dashboard (`main.html`, now `home.html`)

**F12 (Medium) — Rights counts are admin jargon.** The tile subtitle renders "All 6 rights" for admins and "2 rights granted" for regular users (`main.html`, `tile-perms` block). For a business user the word "rights" is system vocabulary, and a count of permissions does not answer the question they actually have: how much can I do here? Recommended fix: Replace counts with plain phrases — "Full access" when all rights are granted, "Limited access (2 of 6 actions)" otherwise — or drop the count entirely and keep the module name and Open affordance.

**F13 (Low) — Dashed border on the admin tile reads as disabled.** The User Management tile is the only card with a dashed border (`tile-admin` styling on `main.html`). Dashed outlines conventionally mean placeholder or unavailable, but this tile is the way into an admin area. Recommended fix: Use a solid border with a light accent tint, or keep the styling and add a small "Admin" badge so the special treatment is explained.

Dashboard evidence: ![Dashboard rendered screen](02-dashboard-sa.png)

### 4.2 User Management list (`users.html`, `users.js`)

**F1 (High) — The list does not scale: no search, filter, sort or pagination.** `drawUsers()` renders every account returned by `GET /api/users` into one table (`users.js`, `loadUsers` and `drawUsers`). The screenshot already shows 30+ rows, names repeat (several "Test Pending" and "T U" accounts), and the only way to find a person is to scroll. As seeded test data grows toward realistic volumes this screen becomes unusable first. Recommended fix: Add a name/email search box, Status and Role filter dropdowns, sortable Name/Email/Status headers, and paginate at roughly 25 rows per page. A client-side implementation over the existing list is enough for Sprint 1 volumes.

**F2 (High) — Action buttons stack into ragged multi-line rows.** A single row can render up to five actions — Approve, Rights, Edit, Send set-password link, Block (`users.js`, `actionButtons`) — and because the Actions column is right-aligned with no width control, buttons wrap to two or three lines per row. Row heights become uneven (see Figure 1), the table doubles in height, and scanning a column of accounts becomes slow. Recommended fix: Shorten the longest label ("Send set-password link" to "Send link"), keep at most two inline actions, and move the rest into a per-row overflow ("...") menu so every account occupies exactly one visual row.

**F3 (Medium) — Role column shows raw role codes.** The Role cell prints the stored `role_code` — lowercase "superadmin", "user" — straight from the API (`users.js`, `drawUsers`). The Add/Edit dialogs call the same values "Superadmin" and "User" in their select options, so the interface contradicts itself, and lowercase codes read like database output. Recommended fix: Map role codes to display labels and render them as chips consistent with the Status column.

**F4 (Medium) — Edit modal rebuilds its data by parsing the rendered row.** `openEditModal()` reads the name, email and role back out of the table cells and splits the display name on whitespace to refill First name and Last name (`users.js`, `openEditModal`). A multi-word last name such as "De la Cruz" lands incorrectly in the fields, and the "you" badge has to be stripped with a regular expression. The API already returns structured user objects; parsing presentation HTML to recover them is fragile by construction. Recommended fix: Keep the array returned by `/api/users` in a client-side map keyed by `user_id` and populate the edit form from that record.

**F5 (Medium) — Action feedback is easy to miss on a long page.** The flash paragraph sits above the table (`users.html`, `#flash`) and has no aria-live semantics; after acting on a row near the bottom of the list, the confirmation appears off-screen, and screen readers do not announce it. Recommended fix: Add `role="status"` to the flash paragraph and scroll it into view after each row action; the message is then both seen and announced.

**F6 (Low) — Native confirm() clashes with the styled dialog system.** Blocking an account uses the browser's native `window.confirm` (`users.js`, block handler) while every other flow uses the styled modal. The jarring system dialog also cannot be styled, translated or tested consistently. Recommended fix: Reuse the existing modal pattern for destructive confirmations.

**F7 (Low) — Password column header is ambiguous.** The column header says "Password" but the values are "Set" and "Not set"; a reader may expect the actual credential or a reset action under that label. Recommended fix: Rename the header to "Password set" (or use a lock icon with a tooltip).

Figure 1 — User Management list:

![Figure 1: User Management list. Stacked action buttons produce uneven row heights; no toolbar for search or filtering.](03-users.png)

### 4.3 Rights dialog (`users.js`)

**F8 (High) — "whole module" checkbox is one-way.** Clicking a module's "whole module" checkbox sets every permission beneath it, but the reverse never happens: tick all permissions by hand and the master box stays unchecked; untick one permission and the master box stays checked (`users.js` binds only the forward direction in the change handler). There is also no indeterminate state for partially-granted modules, so the summary checkbox can lie about the state beneath it. Recommended fix: Sync both directions on every change and set the master checkbox to indeterminate when a module is partially granted.

**F9 (Medium) — The dialog closes itself 800 ms after saving.** `saveRightsBtn` shows "Saved: N granted, M removed." inside the dialog and then closes it on a timer (`users.js`, `saveRightsBtn` handler). An admin granting many rights in sequence gets a flash of confirmation they may not register, and combined with F5 the result can be entirely missed. Recommended fix: Keep the dialog open after saving, show the confirmation text, and let the admin close it explicitly.

Rights dialog evidence: ![Rights dialog rendered screen](04-rights.png)

### 4.4 Module page (`module.html`)

**F10 (High) — Permission chips look like buttons but do nothing.** "What you can do here" renders each permission as a `span.perm-chip` (`module.html`) — a filled, rounded, button-looking tag (Figure 2). Users click "Add Customer" and nothing happens, which is a broken-affordance failure on the first screen of every module. The page even explains the clicks are coming in Sprint 2, but the styling invites the click anyway. Recommended fix: Restyle the chips as passive tags (outline, no fill, no shadow) or render them as a short list under a clearer heading such as "Your rights in this module".

**F11 (Medium) — Developer-facing subtitle on a user screen.** "The server checked your rights again before showing this screen." (`module.html`, `page-sub`) describes the security architecture to the user. Users do not need to know the server re-checked anything; they need to know where they are and what is coming. Recommended fix: Replace with user-facing copy, for example: "You have access to this module. The working screens arrive in Sprint 2."

Figure 2 — Module page:

![Figure 2: Module page. Filled, button-like chips for read-only permissions invite clicks that cannot work.](05-module.png)

### 4.5 Cross-cutting dialog accessibility

**F14 (Medium) — Modals do not trap or restore focus.** `openModal()` focuses the first input, but nothing stops keyboard users from tabbing into the page behind an open dialog, and nothing returns focus to the button that opened it on close (`users.js`, `openModal` and `closeAllModals`). This is the one accessibility gap in an otherwise well-behaved dialog system. Recommended fix: Add a minimal focus trap (cycle Tab within the dialog while open) and restore `document.activeElement` when the dialog closes.

## 5. Prioritized Fix List

The table below is the actionable output of this review and is ordered High first. Effort is Small (under half a day) or Medium (about one day); every row is small enough to be fixed inside a single-screen pull request.

Table 1 — Prioritized fix list (14 findings, High severity first):

| ID | Severity | Screen | Issue | Recommended fix | Effort |
|---|---|---|---|---|---|
| F1 | High | User Management | No search, filter, sort or pagination; every account rendered in one table | Name/email search, Status and Role filters, sortable headers, 25-row pages | M |
| F2 | High | User Management | Up to 5 action buttons per row wrap to 2–3 lines; uneven row heights | Shorten labels ("Send link"), overflow "..." menu, one visual row per account | S |
| F8 | High | Rights dialog | "whole module" checkbox only syncs downward; no indeterminate state | Two-way sync on every change plus indeterminate for partial grants | S |
| F10 | High | Module page | Permission chips are styled like buttons but are inert spans | Restyle as passive tags or a list under "Your rights in this module" | S |
| F3 | Medium | User Management | Role column prints raw codes ("superadmin", "user") | Display labels ("Superadmin") as chips matching the Status column | S |
| F4 | Medium | User Management | Edit modal parses row HTML to recover names | Populate from a client-side user map keyed by `user_id` | S |
| F5 | Medium | User Management | Flash feedback lacks aria-live and sits off-screen on long lists | Add `role="status"` and scroll the message into view after actions | S |
| F9 | Medium | Rights dialog | Dialog auto-closes 800 ms after save; result easy to miss | Stay open, show "Saved: N granted, M removed.", explicit Close button | S |
| F11 | Medium | Module page | Subtitle describes the server to the user | User-facing copy: "You have access to this module." | S |
| F12 | Medium | Dashboard | "All 6 rights" counts are admin jargon | Plain phrases: "Full access" / "Limited access (2 of 6 actions)" | S |
| F14 | Medium | All dialogs | No focus trap; focus not restored on close | Cycle Tab inside the dialog; restore `activeElement` on close | M |
| F6 | Low | User Management | Native confirm() for Block breaks the styled-dialog pattern | Reuse the styled modal for destructive confirmation | S |
| F7 | Low | User Management | "Password" header ambiguous next to Set / Not set | Rename the header to "Password set" | S |
| F13 | Low | Dashboard | Dashed border on the admin tile reads as disabled | Solid border with accent tint or a small "Admin" badge | S |

**Mapping to the sprint plan.** The plan's convention is one planned pull request per task, so the cleanest way to land this list is four small PRs: a User Management PR (F1–F7, about 2 days together), a Rights dialog PR (F8–F9), a Module page PR (F10–F11) and a Dashboard/dialog-polish PR (F12–F14). Log them in the sprint plan as a new bug-fix row (for example S1-UIX-06 "Usability fixes: built screens") so the fix list is tracked with the same discipline as feature work, and reference the finding IDs in pull-request descriptions so the retest in Section 6 can tick each one off.

## 6. Recommendations for the Remaining UIX Tasks

**Status update, December 2026:** since this review was written, S1-UIX-01 (design system), S1-UIX-02 and S1-UIX-03 (wireframes) and S1-UIX-04 (hi-fi mockups) have been delivered and merged to `main`; the paragraphs below are kept as written for the record, and the fourth step — re-running this review after the fix list lands — is the one that remains open.

The sprint plan shows S1-UIX-01 (design system), S1-UIX-02 and S1-UIX-03 (wireframes) and S1-UIX-04 (hi-fi mockups) as Not started, while the screens themselves are already built. That inversion is workable but should be closed deliberately rather than left to drift, in four steps.

First, write the design-system document from the built screens (S1-UIX-01). The tokens already exist in `app.css` — the dark green and teal palette, the chip and panel styles, the button hierarchy — so the document is a capture job, roughly half a day, and the built screens become its reference implementation rather than a deviation from it.

Second, produce the Sprint 2 wireframes before Sprint 2 development starts (S1-UIX-03). S2-DEV-01 and S2-DEV-02 (customer list with search and filter, create and edit forms) are the first tasks of the next sprint; wireframes for them drawn now — incorporating the same list lessons as F1 and F2 — prevent the Sprint 2 screens from repeating the User Management gaps.

Third, align the hi-fi mockups with the fix list (S1-UIX-04). Mockups for login, register, main page, User Management and the Rights dialog should show the corrected patterns — one-row actions, passive permission tags, plain-language module cards — so mockups and implementation converge instead of diverging.

Fourth, re-run this review after the fix list lands. A retest against the same fourteen findings takes about an hour, gives S1-UIX-05 a closed loop, and produces the evidence testers need. Keep this document and its severity scale in the repository and reuse the checklist each sprint.

## Appendix A: Severity Scale Definitions

Severity answers one question: how much does this issue cost a user on a real task? The scale below was applied to every finding in Section 4 and should be reused by future reviews so severities stay comparable across sprints.

Table 2 — Severity scale used by this review:

| Severity | Definition | Action expected |
|---|---|---|
| High | Blocks or materially slows a core task, misleads the user into a failed action, or breaks at realistic data volumes | Fix before the screens are demonstrated or before Sprint 2 starts |
| Medium | Creates friction with a usable workaround, or excludes an accessibility group from feedback | Fix within the current sprint |
| Low | Polish, consistency or wording issue with no task impact | Fix opportunistically in the same pull request as nearby work |

## Appendix B: Reviewed Artifacts

The review is based on the artifacts below, all from the POWER-HOUSE-HOPEProject repository. Findings reference these files by name so developers can jump straight to the relevant code.

Table 3 — Artifacts reviewed for S1-UIX-05:

| Artifact | What it provided |
|---|---|
| `app/templates/main.html` (now `home.html`) | Dashboard tiles, rights-count wording (F12), admin tile styling (F13), zero-rights empty state |
| `app/templates/users.html` | User Management layout, action flash area (F5), Add/Edit/Rights dialog markup (F14) |
| `app/templates/module.html` | Module page subtitle (F11) and permission chips (F10) |
| `app/static/js/users.js` | List rendering without search or pagination (F1), action button stacking (F2), role display (F3), edit modal DOM parsing (F4), block confirmation (F6), whole-module checkbox behaviour (F8), save-then-autoclose (F9), focus handling (F14) |
| `docs/02-dashboard-sa.png` | Rendered Dashboard evidence |
| `docs/03-users.png` | Rendered User Management evidence (Figure 1) |
| `docs/04-rights.png` | Rendered Rights dialog evidence |
| `docs/05-module.png` | Rendered Module page evidence (Figure 2) |
