# Claims in the README

- "VACUUM cannot remove 27,000 dead rows from `orders`, and the page names three holders." | internal/lab/lab_test.go:99 | TestRepairInOrderFreesWhatWasPredicted in the check stage; 12,000 + 9,000 + 6,000
- "The last 15,000 rows go." | internal/lab/scene.go:13 | walked in a browser: 9,000 + 6,000 after the first 12,000
- "Cost: about 110 MB of memory." | oracle.conf:1 | docker stats under --memory 256m showed 105 to 114 MB
- "To check a snapshot in a terminal or a scheduled job:" | main_test.go:10 | the query run on the lab's primary, its output piped into `check`
- "Assumption: PostgreSQL 14 or newer, and a role with `pg_monitor`." | internal/horizon/snapshot.sql:3 | the lab tests passed on servers of version 15 and 16; for 14 the views and columns were only read up
