# Sprint 1 Test Plan — S1-TST-01

**Tester:** Sibulo, Michael  
**Sprint:** Sprint 1  
**Task ID:** S1-TST-01  

## 1. Scope & Objective
Verify the core Sprint 1 features and workflows behave as expected and identify any defects before sprint sign-off.

## 2. Test Environment
- **Branch:** `s1-tst-01` (from `main`)
- **App / Backend:** Local run via `python -m flask` (avoiding blocked `.exe` wrappers where needed)

## 3. Test Cases
- **TC-01:** Verify user registration and login flows work with valid inputs.
- **TC-02:** Verify invalid inputs or unauthorized access return clear error messages without crashing.
- **TC-03:** Verify database/API changes integrate cleanly without regressions.

## 4. Exit Criteria
- All planned Sprint 1 test cases executed.
- Any bugs found are logged with steps to reproduce and expected vs. actual results.