# Claims and where they come from

- "Control results are calculated from the records." | src/exerciseops/controls.py:92 | read controls(); pytest 7 passed
- "Limit: they are sample records, and buttons change them." | src/exerciseops/api.py:146 | pressed Require MFA in Chromium, CC6.1 went to 0
- "**Require MFA** clears that exception at once." | src/exerciseops/api.py:146 | POST /api/accounts/U-4/mfa gave 0 exceptions
- "A response does not turn an exception into a pass." | src/exerciseops/controls.py:96 | saved a response: status "Exception, response recorded", exceptions still 1
- "Limit: ten spaces are accepted as a response, and an overdue restore test leaves the file, response and all, once a new test runs." | src/exerciseops/api.py:43 | saved ten spaces in Chromium
- "It blocks a release approved under the author's own name, one whose tests did not pass, and one where three short rules on admin ports, encryption and data store deletion find a fault." | src/exerciseops/api.py:112 | pytest test_release_gate and test_plan_checks passed
- "Limit: there is no sign in." | src/exerciseops/api.py:106 | read approve(): the name is typed
- "A name of spaces ships and is then marked as an exception." | src/exerciseops/api.py:117 | approver of three spaces answered 200, CC8.1 had 2 exceptions
- "A shipped release's plan cannot be replaced." | src/exerciseops/api.py:92 | pytest: 409 after shipping
- "**Exercise readiness and audit tests read the same restore tests.**" | src/exerciseops/controls.py:105 | one registry restore: EX-313 at risk and A1.3 exception
- "1. Press **Reset sample data**. **Exercises at risk** reads 3 of 3, and each row says what is in the way." | src/exerciseops/static/app.js:80 | seen in Chromium
- "Press **Run restore test** for the scoring database (45 minutes, \"Met\") and for the range image registry (180 minutes, \"Missed\")." | src/exerciseops/api.py:136 | seen in Chromium: 45 and 180
- "Six controls, their tests, and a box to answer a failed test" | src/exerciseops/controls.py:83 | six rows in Chromium

- "The rules read only some resource shapes, so an open port written another way ships." | src/exerciseops/plan.py:12 | a second reader shipped open port 22 written as cidr_ipv4 and as a firewall allow list; a ::/0 rule also shipped

- "It is stored beside the failed test and goes into the evidence file while that test is listed." | src/exerciseops/controls.py:96 | a second reader saved a response on the overdue test, ran a restore test, and the row left the CSV

## Not run

- The Try it steps on the live address: this session's network refuses that host. All five were run in Chromium against a local server.
- The Dockerfile: not built here, and the README does not ask for it.

## Pictures

- Pending. docs/main.webp and docs/after.webp are added later.

## Unsure

- None.
