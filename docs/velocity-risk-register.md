# Velocity and Sprint 4 Risk Register (Sprint 3)

**Updated:** December 8, 2026  **Scrum Master:** Russ Brian B. Vestil

## Velocity (tasks merged, by sprint of the task)

| Sprint | Planned | Merged | Velocity |
|---|---|---|---|
| 1 | 30 | 24 | 80% |
| 2 | 30 | 19 | 63% |
| 3 (so far) | 30 | 9 | 30% |
| 4 (started early) | 30 | 6 | 20% |
| **Total** | **120** | **58** | **48%** |

**Merged by role (all sprints)**

| Role | Planned | Merged | Remaining |
|---|---|---|---|
| Developer | 32 | 16 | 16 |
| DB Admin | 24 | 24 | 0 |
| Tester | 24 | 1 | 23 |
| UI/UX Designer | 20 | 4 | 16 |
| Scrum Master | 20 | 13 | 7 |
| **Team** | **120** | **58** | **62** |

## Burndown (tasks remaining, 120 in total)

| Point in project | Ideal remaining | Actual remaining |
|---|---|---|
| Start | 120 | 120 |
| End of Sprint 1 | 90 | 97 |
| Sprint 3, now (Dec 8) | 45 | 62 |

The ideal line removes 30 tasks per sprint. The rows for the end of Sprints 3 and 4 are added when each sprint ends.

## Analysis
- 58 of 120 tasks are merged (48%), and 62 remain. The team is about 17 tasks behind the ideal line (62 remaining against 45).
- DB Admin has finished all 24 of its tasks, including Sprint 4.
- The Developer completed all 8 Sprint 2 tasks, and has 16 left (8 in Sprint 3, 8 in Sprint 4). S4-DEV-01 is in progress.
- Tester and UI/UX Designer hold 39 of the 62 remaining tasks (Tester 23, UI/UX 16). Tester has 1 of 24 merged, and UI/UX has 4 of 20.
- Finishing the remaining 62 tasks over Sprints 3 and 4 needs about 31 per sprint. Sprint 2 velocity was 19.

## Sprint 4 Risk Register

| # | Risk | Likelihood | Impact | Owner | Mitigation | Status |
|---|---|---|---|---|---|---|
| 1 | Tester has 23 tasks left, and the Sprint 4 sign-off and end-to-end tests (S4-TST-04, 06) need all modules working | High | High | Michael Angelo Sibulo | Agree on dates for the next PRs. Start with the test cases for finished modules (customer, product, HR) | Open |
| 2 | UI/UX has 16 tasks left, and Sprint 4 report and sales screens need wireframes | High | Medium | Mark Akira Despi | One PR per task. Wireframes first, mockups and reviews later | Open |
| 3 | Developer has 16 tasks left (8 Sprint 3, 8 Sprint 4), including Sales, Reports and the audit viewer | Medium | High | Reinz Dumalag | Finish Sprint 3 HR work first, then Sales. Agree with the team on what moves to the backlog | Open |
| 4 | Sprint 3 and Sprint 4 Tester and UI/UX tasks, and Sprint 4 Developer tasks, have no named owner in the Task Plan | High | Medium | Russ Brian Vestil | Ask the team in Messenger and update the sheet | Open |
| 5 | No buffer after Week 8: 62 tasks remain | Medium | High | Russ Brian Vestil | Re-check priorities weekly. Move low-priority items to the backlog by team decision | Open |
| 6 | Missing PR links in the sheet (S1-DEV-03, S1-SM-05) are not counted as merged | Low | Medium | Russ Brian Vestil | Replace them with the real PR links | Open |
| 7 | Customer, product and price history screens were needed before Sales | High | High | Reinz Dumalag | S2-DEV-02 to DEV-08 are now merged | Resolved |
| 8 | Sprint 4 database work was not ready | Medium | Medium | Nathaniel Ong | All DB Admin tasks, including S4-DBA-01 to DBA-06, are merged | Resolved |

## Actions
- Post the risk register in Messenger and confirm owners.
- Review it again at the Sprint 3 review (S3-SM-05) and at Sprint 4 planning (S4-SM-01).
