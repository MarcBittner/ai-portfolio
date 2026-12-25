# Claims

- "Code moves the conversation." | src/opsflow/engine.py:133 | live booking walk; forged state at confirm with text yes booked without a date of birth
- "The model may only label a reply." | src/opsflow/engine.py:142 | test_model_label_used_only_when_allowed and test_model_not_used_on_v1 passed
- "A date or slot number is not taken from it." | src/opsflow/engine.py:144 | code read
- "The pass rate is measured." | src/opsflow/evaluate.py:19 | live 3 · Tune it: 58% and 100%, 5 fixed, 0 regressions
- "On **1 · Find the workflow**, referral scheduling ranks first." | src/opsflow/opportunities.py:12 | live: score 294, start here
- "Untick **Patient text messaging** and all five workflows show as blocked." | src/opsflow/data.py:12 | live untick: five blocked
- "Version v1 passes 58% of 12 scripted conversations and v2 passes 100%, with 0 regressions." | src/opsflow/evaluate.py:36 | live 3 · Tune it
- "The last 300 turns are kept in memory with the text cut to 80 characters. `/api/monitor` has no sign-in and lists recent unclear replies." | src/opsflow/api.py:15 | code read of /api/monitor
- "when configured, up to 200 characters of an unclear reply and the visitor's address go to the gateway." | src/opsflow/engine.py:122 | code read

## Not run
- Nothing: the Run it block was run in a clean copy on Python 3.11 with the port changed; the page answered 200.

## Pictures
pending

## Unsure
none
