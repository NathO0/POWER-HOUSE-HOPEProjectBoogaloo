# Sprint 1 Test Cases — S1-TST-02

**Tester:** Sibulo, Michael  
**Sprint:** Sprint 1  
**Task ID:** S1-TST-02  
**Branch:** `s1-tst-02`  

## TC-01: Happy Path Verification
- **Preconditions:** Application and test environment are running on branch `s1-tst-02`.
- **Steps:**
  1. Open the target page or endpoint for `S1-TST-02`.
  2. Enter valid test data and submit.
- **Expected Result:** Action succeeds and displays the expected confirmation or output.

## TC-02: Invalid / Missing Input Handling
- **Preconditions:** User is on the same screen or API route.
- **Steps:**
  1. Leave required fields blank or enter invalid values.
  2. Attempt to submit.
- **Expected Result:** Clear validation or error message is shown without server/app crash.

## TC-03: Edge Case & Regression Check
- **Preconditions:** Base data is present in the test environment.
- **Steps:**
  1. Test boundary values, unauthorized access, or repeat actions.
- **Expected Result:** System enforces rules cleanly and leaves existing data intact.