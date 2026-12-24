# Claims

- "The gate comes from test results and waivers, and the yes, no or partly verdict from test results." | src/gct/draft.py:33 | live run and questionnaire
- "Its text must contain the resource's name. Another test id written like T04 is rejected." | src/gct/draft.py:72 | tests/test_engine.py verifiers; live note passed
- "A wrong reason or owner can still get through." | src/gct/draft.py:72 | read verify_fix
- "One that uses the words all, every, fully or always is rejected, and so is one that opens with a different verdict." | src/gct/draft.py:81 | read verify_answer; pytest
- "Other wording that overstates is not caught." | src/gct/draft.py:81 | read
- "A resource that is left out of the list is not tested at all." | src/gct/engine.py:32 | read run_tests
- "A missing setting fails its test." | src/gct/engine.py:11 | live Test the tests tab
- "Three sample releases are written in the code, and one uses a federal profile that also requires FIPS-validated cryptography." | src/gct/library.py:108 | live three runs
- "The log shows 10 failed checks and ends with exit code 1." | src/gct/engine.py:64 | live run
- "That failure shows as waived, and 9 still block." | src/gct/engine.py:48 | live waive
- "17 control tests, each a resource type, a field and an operator, some with a value." | src/gct/library.py:39 | live Test the tests: 17
- "A waiver covers one test on one resource." | src/gct/engine.py:8 | read
- "at most four tests are picked for a question." | src/gct/engine.py:171 | read retrieve

- "waivers and due dates count from a fixed date, 2026-12-08, so a waiver, at most 90 days long, does not lapse while the app runs." | src/gct/engine.py:6 | read AS_OF and new_waiver

- "An accepted question that picks none gets a reply saying to ask a person, and no model call." | src/gct/api.py:38 | read min_length; question_plan

## Not run

- none

## Pictures

pending

## Unsure

- none
