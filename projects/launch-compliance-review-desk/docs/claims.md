# Claims checked for the README

Run with the real `potion-base-8M` model: the Run it install and `pytest` (15 passed) in a copy of the folder, and Try it steps 1 to 5 on the live address with a Playwright script.

- "Answers are quoted, not written." | src/launchdesk/answer.py:40 | Asked two sample questions on the live address; each answer was a sentence of the cited policy section. The benchmark listed an uncovered question that was answered
- "A model draft is checked against the sections it cites." | src/launchdesk/llm.py:32 | Local test endpoint returned one true sentence and one with 9 years: the second was rejected. Called `check_draft` with "not kept for 5 years", "seven years" and "a 9-year period": all three passed, so the README says so
- "Code decides the findings and a person decides on them." | src/launchdesk/launches.py:13 | Override without a reason was refused with "Say why you disagree with the finding."; with one it flipped the finding
- "Sign-off is blocked while work is open." | src/launchdesk/launches.py:101 | Signing early gave 409. After all was closed it signed; overriding F4 afterwards made a gap and the signature stayed
- "The server refuses it while a finding is unreviewed or an action is open." | src/launchdesk/launches.py:69 | Same run as above
- "The desk refuses: 5 open actions and 6 unreviewed findings." | src/launchdesk/launches.py:106 | Message read on the live address
- "The card drops to 4 open actions and 5 to review." | src/launchdesk/static/app.js:42 | Card read on the live address after step 2
- "Three search setups are scored on the same 28 questions, and the ones the last setup still gets wrong are listed." | src/launchdesk/data/questions.json:1 | Pressed Run benchmark on the live address; questions.json holds 28

## Not run

- A draft from a real language model: tried only with a local test endpoint and with none set.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp`.

## Unsure

Nothing.
