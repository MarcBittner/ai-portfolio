# Claims checked

- "the chain now ends at 04:20, with 10 minutes to spare" | tests/test_desk.py:19 | pytest
- "Tonight's 42 backup jobs, failed ones first" | src/nightdesk/data.py:104 | pytest, test_report_counts_restarts, and a browser walk
- "clear the other alerts first and the batch misses 04:30" | tests/test_desk.py | pytest, test_working_other_alerts_first_misses_the_batch_deadline
