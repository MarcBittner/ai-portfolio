# Claims: conditional-access-change-gate

Run on a local copy with the printed commands (12 tests passed) and a Chromium walk of the page.

- "A rule that would refuse an account is not enforced." | src/access_gate/store.py:71 | Enforcing the device rule for everyone: refused, 13 clinic accounts named. The legacy rule (3 accounts) and the admin key rule (1 account) were refused too
- "An unknown device counts as not compliant." | src/access_gate/policy.py:57 | The four accounts from the acquired practice are listed with "device state unknown, counted as not compliant"
- "Enforcement follows a report-only run of the same rule." | src/access_gate/store.py:73 | Refused before the report-only run, accepted after it, refused again after one exclusion was unticked. Approver eng01 was refused as the same person. The approver "nobody-real" was accepted through the API, so the README names that limit
- "A leaver is locked out before the group cleanup." | src/access_gate/store.py:139 | First run: sign-in Disabled, two calls ok, the third "503 failed", with an alert. Second run: done, no groups left
- "S --> R[Terraform and Graph request as text]" | src/access_gate/store.py:86 | Read: the rollout code calls both text functions; `app.py` calls neither
- "A second name must approve. On the page the first name is fixed as eng01 and the approver is picked from a list, and the server verifies neither." | src/access_gate/static/app.js:38 | Read: the page sends eng01; the list holds eng02, eng03 and eng01. Through the store, "zed" with approver "nobody" was accepted, "zed" with "zed" was refused
- "`terraform/policies.tf` holds the three rules in report-only state, and a test fails if the text of one of them is missing or changed. Text added around the rules is not noticed." | tests/test_app.py:116 | On a copy: failed with one rule deleted, with one state value changed and with extra spaces in one line. Passed with a line added at the end, and with the whole file inside a comment

## Not run

- The live address: this network refuses it. The Try it steps were done on a local copy.
- `terraform/` against a directory: no account here. A test looks for the three generated rules in the file.

## Pictures

Pending. `docs/main.webp` and `docs/after.webp` are linked and are taken later by a script.

## Unsure

Nothing left. Sentences that could not be shown were deleted.
