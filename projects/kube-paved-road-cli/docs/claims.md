# Claims

- "Plain code decides what is blocked." | src/kpr/checks.py:17 | ran kpr scaffold --sample messy: blocked, exit 2; model team line accepted by merge_model and used
- "A model memo is checked against the computed figures." | src/kpr/memo.py:72 | read memo.write; ran memo.verify on edited texts
- "It does not read every way of writing a figure, and a real figure in the wrong place passes." | src/kpr/memo.py:13 | memo.verify on swapped figures and "five thousand dollars": both passed
- "Approval needs a clean request and a name." | src/kpr/api.py:95 | local page: open change refused before approve, then approved, then opened
- "with three sample tickets" | src/kpr/samples.py:3 | counted SAMPLES
- "Then change a dollar figure in the memo to $9,999 and press it again." | src/kpr/memo.py:36 | local page: a changed figure was reported; memo.verify on $9,999: not ok
- "It exits with code 2 and writes no files when a rule blocks the request." | src/kpr/cli.py:41 | ran kpr scaffold --sample messy: exit 2
- "error budget burn over three pairs of time windows." | src/kpr/render.py:8 | read BURN

## Not run

- `./run.sh setup` failed on this machine because the system Python cannot make a virtual environment with pip. The same environment was made with `uv venv` and `uv pip install -e '.[dev]'`, and the other commands were run in it.
- No live demo: the old address answers 404, and the project is in scripts/not-live-demos.txt. Try it was walked on a local copy.
- No run with a model: the model lines were tested in code only.

## Pictures

Pending.

## Unsure

None.
