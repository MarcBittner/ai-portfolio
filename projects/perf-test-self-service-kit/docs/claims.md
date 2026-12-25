# Claims

- "**Code decides the verdict.** A run fails on a broken threshold, or when its p95 is well above the median of earlier runs compared with their spread." | src/ptk/analyze.py:25 | live demo verdicts on three runs; tests pass
- "**A model's note sentence is added after code's note.** It is dropped unless it names the service and uses no new digits, and a word list rejects some sentences that point the wrong way." | src/ptk/api.py:63 | read; tests/test_api.py passes
- "**A model's answer is checked against its sources.** It must cite a section it was given and use no new digits. A reply that cites no given section is swapped for the closest section." | src/ptk/api.py:95 | read; tests pass
- "**A script needs an endpoint, a rate and two limits.**" | src/ptk/scriptgen.py:25 | live demo incomplete description: refused with four reasons

## Not run

- The `git clone` line: a copy of the checked-out folder was used.
- `python3 -m venv` (inside `./run.sh setup`): ensurepip is missing on this machine, so the environment was made with `uv venv`.

## Pictures

pending

## Unsure

none
