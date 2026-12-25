# Claims

- "A change sends the results back to re-test." | src/interface_desk/db.py:69 | live: after CR-101 all seven showed re-test
- "Go-live needs a current pass on all tests." | src/interface_desk/db.py:74 | live: blocked 7 of 7 after change, 5 of 7 after first run; pytest reaches ready
- "A failure names the change that fixes it." | src/interface_desk/pipeline.py:75 | live UAT-01 trace showed Apply CR-101
- "A resent move can be harmless." | src/interface_desk/pipeline.py:99 | pipeline run: SAT-02 passes once CR-103 is on
- "Go-live needs a current pass on all tests. A test that failed, was not run or needs a re-test keeps it blocked." | src/interface_desk/db.py:74 | code read

## Not run

- Step 4 past UAT-01 was not pressed on the live page; tests/test_api.py reaches go-live against a local PostgreSQL (6 passed).

## Pictures

- pending

## Unsure

- none
