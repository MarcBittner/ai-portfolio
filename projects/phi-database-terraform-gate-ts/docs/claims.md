# Claims

Each quoted sentence is in the README, with the code behind it and what was run against a local copy.

- "Fixed rules decide what is blocked." | src/rules.ts:33 | `npm test`, 14 tests passed; ran the queue and the labelled cases
- "Seven rules look for public access, an open port, missing encryption, short backups, missing delete protection, unencrypted connections and deletion." | src/rules.ts:33 | read the rules; `npm test`, 14 tests passed
- "They know a short list of resource types: a deleted database cluster passed, and so did an open network written as two halves." | src/rules.ts:38 | ran both plans through the rules: no finding
- "A model's fix gets the same check as the drafted one." | src/model.ts:42 | `npm test`, 14 tests passed; the same `verify` is called for both
- "It may set only listed settings to safe values, and the rules run again on the result." | src/rules.ts:105 | `npm test`, 14 tests passed; an extra setting and an unknown resource were rejected
- "The gate can still accept a fix that is too strict: one that removed the whole list of inbound rules passed." | src/rules.ts:116 | ran `verify` with an empty list of inbound rules: accepted
- "Some changes get no automatic fix." | src/rules.ts:124 | `npm test`, 14 tests passed; amended the rename: refused
- "Deleting a database, or encrypting one that is already running, is left to a person." | src/rules.ts:57 | read the rule; the labelled cases include both
- "The gate sees only the plan, so it does not know if a backup exists." | src/rules.ts:85 | read the code: the plan is the only input
- "A model's note is checked before it is shown." | src/model.ts:53 | `npm test`, 14 tests passed
- "A note that names an unknown resource, or calls a blocked change safe, is replaced with one written by code." | src/model.ts:80 | `npm test`, 14 tests passed; ran sample notes through the check
- "The second test is a list of phrases, and "poses little danger" got through." | src/model.ts:58 | ran this phrase through the check: accepted
- "A merge needs a passed check and a name." | src/queue.ts:97 | `npm test`, 14 tests passed; merged an ejected change with curl: 409; merged without a name: 422
- "The rules run once more at the moment of merging." | src/queue.ts:98 | read the code; `npm test`, 14 tests passed
- "The name is typed, not verified, and the page fills in "release owner" when it is left empty." | src/static/index.html:136 | pressed Approve and merge with no name: approved by release owner
- "The gate gets 13 of 13 right, and the shortcut "block any delete" gets 6." | src/evaluate.ts:42 | pressed Run the labelled cases: 13 of 13 and 6 of 13
- "Tests: 14 tests cover the rules, the fixes, the queue, the notes and the API." | test/gate.test.ts:29 | `npm test`, 14 tests passed
- "The page opens on port 8080." | src/main.ts:9 | `npm start` with `PORT` set for the test run

## Not run

- The live address: this environment's network refuses it, so the steps were done on a local copy. Whether the live copy runs the same code was not checked.
- A live model: no gateway was reachable, so its fix and note were not seen.

## Pictures

- `docs/main.webp` and `docs/after.webp`: pending, made later by a script.

## Unsure

- None. Sentences that could not be shown were left out.
