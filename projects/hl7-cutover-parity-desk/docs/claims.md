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
- "The message as the old engine sent it and as the new one sends it" | src/paritydesk/static/index.html:117 | app: two texts, "Old engine sent" and "HealthConnect sends"
- "One that does not start with `MSH|^~\&|`, apart from spaces before it, is refused with a reason." | src/paritydesk/hl7.py:35 | API, on the three feeds: an empty text, `msh` in small letters and PID before MSH got a 422 with the reason; a header after spaces and a blank line was read
- "An admit message also needs a PID segment, and an imaging order needs ORC and OBR." | src/paritydesk/hl7.py:48 | API: each one missing got a 422 that names it, also `pid` in small letters; an empty PID segment was accepted
- "An admit message without PV1 is accepted until the ward fix is applied, and a lab message with only a header is accepted." | src/paritydesk/hl7.py:65 | app: header and PID went through, then "This feed needs a PV1 segment" once both fixes were applied; API: a lone header on the lab feed returned 200

## Not run

- The Try it steps on the live address: this network refuses it. They were done on the local app.
- `iris/verify.sh`: it needs Docker and the engine's image, and there is no Docker daemon here. That the file was recorded from the real engine is taken from the script and the test, not repeated.
- The Dockerfile: same reason. The README does not print it.

## Pictures

- `docs/main.webp`, "The no go banner, the three feeds and the differences to settle": opened the file, it shows all three.
- `docs/after.webp`, "One message as each engine sends it, above the cutover note": opened the file, it shows ADT0001 twice and the note below.

## Unsure

- Whether `tests/iris_output.json` still matches the classes, since the recording could not be repeated.
