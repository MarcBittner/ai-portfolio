# Claims

Run on a local copy with `uvicorn buildops.api:app`, a stand-in model gateway and a headless browser.

- "Farm numbers for a day of invented builds appear, with five root causes under them." | src/buildops/farm.py:50 | pressed Analyze build farm
- "The wrong text is caught and the template text is shown." | src/buildops/engine.py:147 | ticked the box and pressed Explain
- "Code finds and sizes the causes." | src/buildops/analyse.py:136 | read analyse.py; no model call there
- "Model text gets a partial check." | src/buildops/verify.py:9 | simulated a wrong answer; "Delete the whole cache disk on these agents." passed
- "A large change cannot be approved whole." | src/buildops/store.py:33 | pressed Approve on the queue change; refused
- "Apply needs an approval." | src/buildops/store.py:49 | read apply(); the button is disabled until approved
- "anyone who can call the app can approve" | src/buildops/api.py:71 | no sign-in code
- "Scattered errors are left out." | src/buildops/analyse.py:11 | read MIN_HITS and MIN_RATE; three one-off builds left out
- "24 builders in four pools." | src/buildops/farm.py:10 | read POOLS
- "4 development and 4 held-out seeds, plus farms with no problem and a few wrong texts." | src/buildops/evaluate.py:9 | ran the eval
- "One test that looks for the page title fails." | tests/test_core.py:222 | ran pytest: 20 passed, 1 failed
- "Some odd reply shapes fail the request." | src/buildops/model.py:43 | stand-in replied `[]` and null content; both gave HTTP 500
- "visitors share the proposals, and an approval cannot be taken back until a restart" | src/buildops/store.py:21 | read register()

## Not run

- Live address: this session's network does not allow it. All Try it steps were done on a local copy.
- A real model: none was available.

## Pictures

Pending.

## Unsure

None.
