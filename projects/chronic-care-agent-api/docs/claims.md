# Claims, checked against the code

Each quoted sentence is followed by the place in the code and by what was run. "Local run" means the commands under Run it, in a clean copy.

- "Code decides what is urgent. Fixed limits are compared with the latest reading of each kind, before a draft is asked for. The model gets the result and cannot change it. The limit: only the latest reading counts, so a low glucose is no longer flagged once a newer normal one arrives." | src/ccapi/rules.py:11 | Browser with a stub model: the urgent label stayed whatever the reply was; the draft call computes flags first. Break attempt: glucose 48 on one day and 110 on the next gives no flag
- "A model draft is checked before it is kept. Dosing words, comforting words on a flagged patient, more than 90 words, or a number outside the flagged data send it back to the template. The limit: it is a word list. "Take two extra tablets tonight" got through in our test, so the clinician still has to read each draft." | src/ccapi/agent.py:26 | Stub model in the browser: "Skip your next dose." and "Your readings look normal." fell back to the template. Break attempt: "Take two extra tablets tonight." was kept
- "A clinician's edit passes the same check. An edit that fails is refused and the draft stays pending. The limit is the same word list." | src/ccapi/api.py:117 | Browser: the edit was refused with the reason, and the review stayed pending until Approve
- "A decision sends no message. It records the text, the status and the reviewer in memory, and there is no sending code. The limit: the page fills in one fixed reviewer name, so the log does not prove who decided. The urgent label does not restrict who may approve." | src/ccapi/api.py:107 | Read the whole of the code: the only outgoing call is in llm.py. The page sends one fixed reviewer; the API accepts another name of two or more characters
- "Doubtful readings are held back. An unknown code, a wrong unit or a value outside a plausible range is listed with its reason and left out. The limit: a wrong value inside the range is accepted." | src/ccapi/sync.py:16 | Browser: o9 and o10 held with reasons. The check covers code, unit and range only
- "On the first try after a restart, the health record service fails twice and answers on attempt 3." | src/ccapi/fhir_source.py:50 | Browser after a reset: "after 3 attempt(s)". The call counter then lets later syncs through on attempt 1
- "The latest 60 events, each with a request id" | src/ccapi/api.py:130 | Read in the code
- "Retries: the four attempts follow each other without a pause. After the last one the API answers 502." | src/ccapi/api.py:73 | Source set to fail nine times: gave up after 4 calls in 0.0 s; the test suite sees 502

## Not run

- A real model: a local stub endpoint with fixed replies was used.
- The live address: the network of this session refuses the host. The Try it steps were done in Chromium against a local run.
- The container image: no container engine was running here. The README prints no container command.
- The badge and link addresses outside the repository were not opened, for the same network reason.

## Pictures

- `docs/main.webp`: pending
- `docs/after.webp`: pending

## Unsure

- That the live address serves this version of the code. It is taken from the old README.
