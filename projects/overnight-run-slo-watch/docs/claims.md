# Claims

- "Code works out the alert from the log." | src/gate/domain.py:129 | ran each case in the app; alerts came from truth() with the values shown
- "The limit: the thresholds are fixed, and a run that stops between two stages raises no alert." | src/gate/domain.py:155 | called truth() on a log with ingest and features ok and no next stage at 04:50; returned None
- "A model alert must match on four fields." | src/gate/domain.py:200 | fake gateway: a string value was rejected; an extra key and a false summary were accepted
- "Action, stage, number and cited events must equal what code derives." | src/gate/domain.py:200 | same run; bad proposals in the app were rejected
- "The limit: the model's summary sentence is only checked for length, and it is shown with the proposal." | src/gate/domain.py:204 | fake gateway reply with summary "All is fine, the run finished." was verified and shown
- "Quiet runs do not reach the model." | src/gate/engine.py:40 | read the branch; the app returned "No change proposed" for on-track
- "The limit: the model cannot catch a problem the rules miss." | src/gate/engine.py:40 | same branch
- "A failed check falls back to the code's answer." | src/gate/engine.py:65 | fake gateway string value and "{bad" both ended with chosen=deterministic
- "So does a text reply with no JSON object, or no configured model." | src/gate/engine.py:63 | fake gateway "{bad"; app with no LLM_GATEWAY_URL
- "The limit: some malformed replies, such as cited objects instead of event ids, end in a server error." | src/gate/domain.py:198 | fake gateway evidence [{}] raised TypeError from engine.run
- "Ten prepared run logs, each with a short description" | src/gate/domain.py:53 | /health reported 10 cases
- "With a gateway set, Ask the model first on a run with an alert sends it the run log and the visitor's address." | src/gate/llm.py:28 | read the request: prompt is the case body, header x-visitor-id from api.py:28
- "The latest 50 approvals and rejections since the server started" | src/gate/api.py:111 | read the slice; the second reader made 60 approvals and got 50 back

## Not run

- Live address: refused by this session's network, so the Try it steps were run on a local server of the same code.
- A real model gateway: not available; the model path was run against the test fake.

## Pictures

Pending. A script adds them.

## Unsure

Nothing.
