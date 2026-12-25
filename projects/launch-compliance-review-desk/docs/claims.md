# Claims checked for the README

The embedding model could not be downloaded here, so the app and tests ran with a stand-in embedding (hashed words and letter triples) passed in place of `potion-base-8M`. Keyword search, rules, checks and screens are the real code.

- "Answers are quoted, not written." | src/launchdesk/answer.py:40 | Asked the three sample questions in the local app; each answer was a sentence of the cited policy section. The benchmark listed an uncovered question that was answered
- "A model draft is checked sentence by sentence." | src/launchdesk/llm.py:32 | Local test endpoint returned one true sentence and one with 9 years: the second was rejected. "not kept for 5 years" and "seven years" both passed, so the README says so
- "Code decides the findings and a person decides on them." | src/launchdesk/launches.py:13 | Override without a reason was refused with "Say why you disagree with the finding."; with one it flipped the finding
- "Sign-off is blocked while work is open." | src/launchdesk/launches.py:101 | Signing early gave 409. After all was closed it signed; overriding F4 afterwards made a gap and the signature stayed
- "The server refuses it until every finding is reviewed and every action closed." | src/launchdesk/launches.py:69 | Same run as above
- "The desk refuses: 5 open actions and 6 unreviewed findings." | src/launchdesk/launches.py:106 | Message read in the local app
- "The card drops to 4 open actions and 5 to review." | src/launchdesk/static/app.js:42 | Card read in the local app after step 2
- "Three search setups are scored on the same 28 questions, and the ones the last setup still gets wrong are listed." | src/launchdesk/data/questions.json:1 | Pressed Run benchmark; `len(QUESTIONS)` is 28

## Not run

- The live address: blocked by the network here. Steps 1 to 5 were done on the app running locally, with the stand-in embedding. The benchmark percentages are therefore not quoted in the README.
- The download of the embedding model on first start: its host is blocked here.
- A draft from a real language model: tried only with a local test endpoint and with none set.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp`.

## Unsure

Whether `potion-base-8M` changes the outcome of step 3 or 4. The tests in `tests/test_desk.py` assert both outcomes with the real model.
