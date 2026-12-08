# Final Review, Retrospective and Project Report

**Project:** POWER-HOUSE HOPE Project (Information Management)
**Date:** December 8, 2026
**Scrum Master:** Russ Brian B. Vestil
**Team:** Reinz Dumalag (Developer), Nathaniel Ong (DB Admin), Michael Sibulo (Tester), Mark Despi (UI/UX Designer), Russ Brian Vestil (Scrum Master)

## 1. Project Summary
Four sprints of two weeks each (8 weeks) to build the HOPE information system: user management and rights, customer, product and price history, human resources, sales and payments, reports, and an audit log. Work was tracked in a Task Plan sheet (one task = one pull request) and on a GitHub Sprint Board.

## 2. Results by Sprint

| Sprint | Planned | Merged | Velocity |
|---|---|---|---|
| 1 | 30 | 29 | 97% |
| 2 | 30 | 19 | 63% |
| 3 | 30 | 19 | 63% |
| 4 | 30 | 14 | 47% |
| **Total** | **120** | **81** | **68%** |

## 3. Results by Role

| Role | Member | Planned | Merged |
|---|---|---|---|
| Developer | Reinz Dumalag | 32 | 32 |
| DB Admin | Nathaniel Ong | 24 | 24 |
| Tester | Michael Sibulo | 24 | 5 |
| UI/UX Designer | Mark Despi | 20 | 5 |
| Scrum Master | Russ Brian Vestil | 20 | 15 |
| **Team** | | **120** | **81** |

## 4. What Was Delivered
- Repository with branch protection, PR template and issue templates
- Database: migrations, seed data, views, constraints, audit log, backup and restore (all 24 DB tasks)
- Application: registration, login, password reset, user management, rights, main page
- Business modules: customer, product and price history, human resources, sales and payments, reports and audit log viewer (all 32 Developer tasks)
- A standalone Windows demo build released on GitHub (PowerHouseDemoApp)
- Planning and tracking: sprint boards, planning notes, impediment logs, velocity and burndown, risk register, carryover review and review reports for each sprint

## 5. What Was Not Delivered
- Tester: 19 tasks (S1-TST-04, S2-TST-01 to TST-06, S3-TST-01 to TST-06, S4-TST-01 to TST-06)
- UI/UX Designer: 15 tasks (S2-UIX-01 to UIX-05, S3-UIX-01 to UIX-05, S4-UIX-01 to UIX-05)
- Scrum Master: S4-SM-01 to SM-05, until their pull requests are merged

## 6. Final Retrospective

**What went well**
- DB Admin finished all of its work, including Sprint 4 tasks ahead of schedule.
- The Developer cleared the whole Sprint 2 and Sprint 3 backlog and finished every Sprint 4 task.
- Every merged PR followed the workflow: a branch, the PR template, an issue link and a teammate's approval.
- Branch protection kept `main` stable, and a bad merge was undone with a revert.

**What didn't go well**
- Tester and UI/UX Designer delivered far less than planned (Tester 5 of 24, UI/UX 5 of 20).
- Some tasks had no named owner or no issue until late in the project.
- Work was carried over from sprint to sprint instead of being finished on time.
- Some members did not update the Task Plan with their PR links, so the Scrum Master updated them from GitHub.

**Lessons learned**
- Assign an owner and create the issue for every task before the sprint starts.
- Check in with every role mid-week, not only at the sprint review.
- Plan carry-over explicitly rather than letting it pile up.
- Keep the one-task-one-PR rule, because it makes progress easy to count.

## 7. Risks and Impediments
Logged in `docs/impediment-log.md`, `docs/sprint-2-impediment-log.md`, `docs/sprint-3-impediment-log.md`, `docs/sprint-4-impediment-log.md` and `docs/velocity-risk-register.md`. Open at the end: Tester and UI/UX Designer tasks not completed, and Task Plan rows that were updated late.

## 8. Peer Evaluations
The form, ratings and summary are in `docs/peer-evaluations.md`.

## 9. Recommendations for Future Teams
- Hold weekly check-ins for every role.
- Start testing and design work in the first week of each sprint, not after development.
- Keep the Task Plan and the board updated as soon as a PR is merged.
- Share the demo build early so the whole team can test it.

## 10. Links
- Repository: https://github.com/Ras-cymk/POWER-HOUSE-HOPEProject
- Sprint Board: https://github.com/users/Ras-cymk/projects/1
- Demo release: https://github.com/Ras-cymk/POWER-HOUSE-HOPEProject/releases/tag/Demo
