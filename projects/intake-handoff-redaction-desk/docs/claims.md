# Claims

- "The model gets the masked text." | src/handoff_desk/pipeline.py:12 | read run(): split, then mask, then chat with the masked text; pytest -q
- "Clinical sentences are removed and identifiers are replaced with tags in code, before the call." | src/handoff_desk/pipeline.py:13 | live: sample 1 showed tags and the held sentence
- "A model value outside the allowed services, payers, times, visit modes or actions is dropped for the rule-based value." | src/handoff_desk/ticket.py:45 | pytest -q
- "The model is not called and the approve request is refused." | src/handoff_desk/api.py:63 | live: sample 3, approve button disabled; pytest -q
- "Each send carries a key made from the note and ticket, and the stand-in scheduler keeps one record per key." | src/handoff_desk/scheduler.py:21 | live: second approve created nothing new
- "The log shows each send attempt to the stand-in scheduler and how many records the ticket has." | src/handoff_desk/scheduler.py:30 | ran scheduler.send: 503, lost response, created
- "up to 500 runs, and then drops the oldest." | src/handoff_desk/api.py:53 | read api.py

## Run

pytest -q: 9 passed. Try it steps 1 to 5 run on the live address with a headless browser.

## Not run

- ./run.sh setup as printed: this machine has no ensurepip, so the venv was made with another tool.

## Pictures

Pending, added by script: docs/main.webp, docs/after.webp.

## Unsure

None.
