# Claims

Paths are relative to the project folder. Local runs used a copy of the folder, `./run.sh setup`, `./run.sh test` (23 passed), `./run.sh serve` with `PORT=8104`, on Python 3.13.

- "Each risk quotes the line that raised it." | src/credential_review/plan.py:88 | step 1 on the live address: each risk row showed a source line number and its text
- "**Code decides the verdict.** The model's reply can fill only the plan note and the diagnosis paragraph." | src/credential_review/standards.py:169 | read api.py and explain.py: `ready` is computed from findings before any model call; the reply is returned only as `brief.text` and `explanation.text`
- "**Model replies get a digit check.** Commas are dropped, then a number with two or more digits in the reply must also appear in the computed text sent to the model." | src/credential_review/explain.py:28 | called `explain.valid` against the motor-vehicles plan facts: "40 weeks" rejected; "4 weeks" kept
- "**An agency record date that does not parse blocks READY.** The record is skipped and reported as a finding." | src/credential_review/build.py:132 | step 3 on the live address: WA-3002 and WA-3003 skipped, two map.parse findings, NOT READY
- "The limit: a date that parses in the wrong order raises no parse finding." | src/credential_review/diagnose.py:99 | step 4: two more records parse under day/month and are only counted in the cause's note
- "It lists up to four findings, then log lines that match its keyword." | src/credential_review/diagnose.py:58 | step 4: map.parse showed two values and two log lines
- "It leaves out lines containing \" ok \" or ending in ok." | src/credential_review/diagnose.py:61 | second reader: a matching line with " ok " was not listed
- "It means the 17 rules found nothing in what they were given." | src/credential_review/standards.py:33 | counted the entries of `RULES` (17); pasted a credential with `SSN`, a nested `ssn`, a status URL of `https://` and no signature: no findings
- "No rule checks whether a credential has already expired." | src/credential_review/standards.py:98 | read every check; the fixed workforce flow reaches READY although WA-3001's source expiry is 2026-10-03, before the fixed day
- "A pasted document with an unexpected shape, or a setting of the wrong type sent to the API, can cause a server error." | src/credential_review/standards.py:110 | POST /api/validate with `{"credentialSubject":5}` answered 500; POST /api/generate with `validity_days` "x" answered 500
- "**Eval:** 150 generated cases, 52 of them clean, with faults for 10 of the 17 rules." | src/credential_review/evaluate.py:95 | `./run.sh eval` PASSED and step 6 on the live address showed 52 clean controls, 98 faulty, 10 rule rows

## Not run

- Try it steps: all five were run on the live address with a headless Chromium, model box ticked, and again on a local server without a gateway.
- A model gateway was not set up locally; the model path was seen on the live address only.
- The Dockerfile was not built.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and not yet made.

## Unsure

Nothing.
