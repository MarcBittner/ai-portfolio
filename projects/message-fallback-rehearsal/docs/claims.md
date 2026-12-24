# Claims and how they were checked

Each line: the sentence, the code behind it, and what was run.

- "Of 400 customers, 101 got it twice and 13 got nothing." | tests/test_run.py:122 | `pytest tests/test_run.py -k guided_path`; also counted by hand from the arrivals in the answer of /api/rehearse
- "The 101 becomes 12, and one limit is still broken." | tests/test_run.py:123 | `pytest tests/test_run.py -k guided_path`; 12 of 400 is 3%, over the limit of 1.5%
- "In the row for 90 s, press **Use this wait**." | tests/test_run.py:55 | `pytest tests/test_run.py -k as_built`; pressed in a browser at 1360 and 390 px
- "A short wait fails on doubles and a long one on lateness." | tests/test_run.py:55 | the table on the page with the five fixes on: 15 to 75 s fail on doubles, 120 and 180 s on lateness
- "Runs the integration for 400 customers, groups the failures by cause and compares waiting times" | src/rehearsal/run.py:8 | `pytest tests/test_run.py -k every_customer`
- "Reads delivery receipts in CSV or JSON and finds customers with two messages, none or a late one" | src/rehearsal/logs.py:180 | `pytest tests/test_logs.py -k hand_worked`; the 35 doubles of the sample log were counted again with a separate script
- "The verdict is only as good as the faults you assume, and it comes from one set of 400 invented customers." | src/rehearsal/run.py:8 | `pytest tests/test_run.py -k seven_other`
- "Its choice has to read the whole log." | src/rehearsal/logs.py:147 | `pytest tests/test_api.py -k wrong_or_broken`
- "Code tries the choice on each row: times must parse, statuses need a meaning, and one message id may belong to one order only." | src/rehearsal/logs.py:147 | `pytest tests/test_logs.py -k wrong_choice`
- "It works without a model." | src/rehearsal/columns_model.py:69 | `pytest tests/test_api.py -k "without_a_model or dead_model"`; the container was run with LLM_GATEWAY_URL unset and with a dead address
- "Each has a test with the fix off and on." | tests/test_relay.py:48 | `pytest tests/test_relay.py`
- "That a cancelled message arrives all the same in 15% of cases is fixed in `provider.py`." | src/rehearsal/provider.py:13 | read in the code
- "90 s meets the limit for doubles exactly, with 6 of 400." | tests/test_run.py:124 | `pytest tests/test_run.py -k guided_path`; 6 of 400 is 1.5%
- "In a test with seven other sets of customers, six pass and one has one late message too many." | tests/test_run.py:107 | `pytest tests/test_run.py -k seven_other`; 1 to 6 doubles and 5 to 7 late in each set
- "A log holds at most 20,000 entries." | src/rehearsal/logs.py:12 | a log of 20,000 entries was read in the container with 128 MB, eight at the same time
- "At most 60 model calls an hour." | src/rehearsal/columns_model.py:12 | `pytest tests/test_api.py -k hourly`
