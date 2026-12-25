# Claims

- "The request has to back a model's values." | src/landingzone/intent.py:118 | read merge(); tests passed
- "The limit: the check is a loose text match, so a region can pass as a fragment of another word, and an odd reply can cause an error." | src/landingzone/intent.py:96 | merge() with a proposed region "us" on a text containing "plus" kept it (the region gate then blocks it)
- "Gates are code." | src/landingzone/gates.py:36 | live walk: the risky sample was blocked on slo, budget and safety
- "\"Let anyone on the internet read the bucket\" passes." | src/landingzone/intent.py:28 | local call of intent.risks and gates.evaluate: no gate failed
- "Files are filled from the checked values." | src/landingzone/render.py:1 | read render.py; live files showed the request's brand, region and environments
- "The model's note is checked for digits." | src/landingzone/note.py:33 | live: the payment outage note was rejected and the facts shown
- "The limit: the check does not read meaning, and words, symbols, commas or a leading decimal point can slip a wrong figure through." | src/landingzone/llm.py:58 | llm.grounded passed a text with "ten times" in words

## Not run

- `python3 -m venv .venv` and `pip install`: this machine's python3 cannot make a venv; the same venv and editable install were made with uv. pytest (8 passed) and the eval (PASS) were run. The server was not started for this project; the live address was walked instead.

## Pictures

Pending: main.webp and after.webp are added by a later script.

## Unsure

Nothing.
