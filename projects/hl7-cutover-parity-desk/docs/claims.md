# Claims: hl7-cutover-parity-desk

Runs were local: the app from the Run it block, driven with a headless Chromium, and the tests on Python 3.13.18 and 3.11.18 (14 passed on both).

- "The feed shows 4 of 4 messages match." | src/paritydesk/desk.py:80 | app: "Ready to sign 4 of 4 messages match"
- "Go needs three signed feeds." | src/paritydesk/desk.py:84 | app: NO GO after one and two feeds, GO after three; `test_go_needs_all_three_signed`
- "A feed can be signed only when each difference is fixed or accepted." | src/paritydesk/desk.py:76 | `replay` with signatures only: no go; with one fix missing: no go; `test_cannot_sign_a_feed_with_open_differences`
- "One hand-written request with every decision filled in also gets a go." | src/paritydesk/app.py:37 | one replay with the six fixes, three acceptances and three signatures: go is true
- "A mapping fault cannot be accepted away." | src/paritydesk/desk.py:66 | `replay` with acceptances and no fixes: no go; `test_a_defect_cannot_be_accepted_away`
- "Only the sender name is on the list of intended changes, and it needs a written reason." | src/paritydesk/data.py:139 | `replay` with a blank reason: no go
- "The Python copy is held to output recorded from the real engine." | tests/test_parity.py:18 | the test passed; the recording itself was not repeated, see Not run
- "The page runs a Python copy, and a test compares it with 48 recorded results." | src/paritydesk/cases.py:13 | `len(cases())` is 48; `test_every_case_was_recorded_on_iris`
- "Twelve sample messages find only what they contain." | src/paritydesk/data.py:66 | counted: 12 messages in three feeds
- "They show six mapping faults." | src/paritydesk/data.py:123 | counted: 6 fixes; `test_draft_mapping_shows_each_planted_fault`
- "A ward code that is missing from the table passes through unchanged, with no warning." | src/paritydesk/hl7.py:68 | transformed a message with ward 5N and the ward fix on: 5N came out

## Not run

- The Try it steps on the live address: this network refuses it. They were done on the local app.
- `iris/verify.sh`: it needs Docker and the engine's image, and there is no Docker daemon here. That the file was recorded from the real engine is taken from the script and the test, not repeated.
- The Dockerfile: same reason. The README does not print it.

## Pictures

Pending: `docs/main.webp` (first load) and `docs/after.webp` (Admits and transfers signed, Lab results open).

## Unsure

- Whether `tests/iris_output.json` still matches the classes, since the recording could not be repeated.
