# Claims

Each quoted sentence is in the README, with the code behind it and what was run against a local copy.

- "Fixed rules find the errors." | src/lib/server/checks.ts:98 | `npm test`, 8 tests passed; pressed Diagnose on the samples
- "They look for five kinds: wrong dose, wrong side, a symptom denied that the patient reported, an exam that was not done, and an order missing from the plan." | src/lib/server/checks.ts:96 | `npm test`, 8 tests passed; one note per kind
- "They work from short word lists, so a drug or symptom outside the lists goes unseen." | src/lib/server/checks.ts:3 | ran `check` on a note with a drug outside the list: no finding
- "A model draft has to pass the same rule that caught the error." | src/lib/server/rewrite.ts:55 | `npm test`, 8 tests passed, including a stand-in model that repeats the error
- "It must also be one short line that holds the right fact." | src/lib/server/rewrite.ts:47 | `npm test`, 8 tests passed; stand-in drafts
- "The rule reads facts, not meaning: a stand-in model's "Stop metformin 1000 mg twice daily." was accepted, so a physician still has to read the note." | src/lib/server/rewrite.ts:55 | ran the desk with a stand-in model that answered this sentence: it was accepted and the note was filed
- "The correction works without a model." | src/lib/server/rewrite.ts:78 | `npm test`, 8 tests passed; Apply fix with no model address set
- "If the model fails or its draft is refused, code corrects the sentence by a fixed rule for each kind of error, and the page names the source." | src/lib/server/rewrite.ts:78 | Apply fix with no model address set: page shows Rule correction (no model text used)
- "This covers the same five kinds of error and no others." | src/lib/server/rewrite.ts:23 | read `ruleFix`; `npm test`, 8 tests passed
- "A note with a known error is not sent." | src/lib/server/desk.ts:70 | `npm test`, 8 tests passed; sent the cough note while it still had the error
- "The send step runs the five checks itself, whether or not the guards are on." | src/lib/server/desk.ts:70 | sent with the guards off: refused
- "It stops only what the word lists can see." | src/lib/server/checks.ts:3 | ran `check` on a note with a drug outside the list: no finding
- "Sending the same note again makes no second copy." | src/lib/server/fhir.ts:26 | `npm test`, 8 tests passed; pressed Sign and send to EHR twice
- "The document key is made from the note text." | src/lib/server/fhir.ts:10 | read the code; second send returned the same document
- "Changed text gets a new key and files as a new document, and a reset empties the store." | src/lib/server/fhir.ts:10 | changed a filed note and sent it again: a second document; after a reset the numbering starts over
- "The page opens on port 5173." | package.json:6 | `npm run dev`: opened on 5173
- "Runs 13 labelled notes through the guards that are on, and counts errors caught and false alarms" | src/lib/server/evalset.ts:1 | pressed Replay evaluation set; counted the cases
- "Data: the notes, transcripts and 13 test cases are written in the code." | src/lib/server/evalset.ts:1 | counted the cases
- "Tests: 8 tests cover the rules, the repair with and without a model, refused drafts, and single filing." | tests/desk.test.ts:11 | `npm test`, 8 tests passed

## Not run

- The live address: this environment's network refuses it, so the steps were done on a local copy. Whether the live copy runs the same code was not checked.
- A correction by a real model: no gateway was reachable. A stand-in model was used.
- `npm run build` and `npm start`: not printed in the README.

## Pictures

- `docs/main.webp` and `docs/after.webp`: pending, made later by a script.

## Unsure

- None. Sentences that could not be shown were left out.
