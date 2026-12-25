# Claims

- "Under **Assessments due under contract**, Northfield Health Network is overdue by 11 days." | src/assessment_desk/seed.py:13 | live demo table after Reset sample data
- "The result line reads 6 new and 5 control tests failed, and each finding has a fix-by date." | src/assessment_desk/desk.py:80 | live demo: "Run 1: 6 new, 0 closed by retest, 5 control tests failed."
- "A retest closes a finding." | src/assessment_desk/desk.py:89 | live demo: fix applied, then closed by retest on run 2; upload of an empty Results list then assess closed the finding
- "The fix clock starts when a finding is first seen." | src/assessment_desk/desk.py:80 | upload empty report, assess, restore, assess: first_seen moved from the seeded date to today
- "No target is not a pass." | src/assessment_desk/controls.py:61 | pytest test_missing_resource_is_not_a_pass
- "The report carries a fingerprint of its evidence." | src/assessment_desk/desk.py:100 | recomputed the digest from run controls and scanner report: equal
- "Seven tests, their framework references and the settings they read" | src/assessment_desk/controls.py:23 | CONTROLS has seven entries; live report lists CT-01 to CT-07
- "Three customers, their next due date, open findings and those past the fix date" | src/assessment_desk/seed.py:13 | live demo table
- "A report over 512,000 bytes or without a Results list is refused." | src/assessment_desk/api.py:16 | pytest test_api_walk: 600,000 bytes gave 413, "[1]" gave 422

## Not run

- The run block's last command was run on another port (9331) for /health; the Try it steps were done on the live address.

## Pictures

pending

## Unsure

