# Claims

- "Rules decide and the model writes the note." | src/operator_run/decide.py:9 | pytest; live local runs of D-1001, D-1003, D-1005, D-1006
- "The customer's message is not sent to the model." | src/operator_run/draft.py:45 | read the prompt built in write()
- "The prompt holds a name placeholder, the case id, the amount, the outcome and the reason." | src/operator_run/draft.py:45 | read
- "A draft that fails the checks is replaced by a template." | src/operator_run/draft.py:58 | pytest with a stub gateway
- "The page asks a person before large refunds and flagged cards." | src/operator_run/operator.py:76 | local runs: D-1003 and D-1005 stopped for approval
- "For a refund over 500 dollars, or a flagged card, a rejection or three minutes of silence ends the run with nothing executed." | src/operator_run/operator.py:38 | reject tried locally; silence tried by a reader, ended at 180 s
- "The action log is hash-chained." | src/operator_run/audit.py:35 | local run: verify gave intact, forge gave broken at entry 2
- "BM25 written in the project over ten policy passages" | src/operator_run/data.py:5 | read

## Not run
- The hosted demo: `scripts/not-live-demos.txt` lists this project as taken down and the address redirects to the repository, so the README claims no live demo. Try it was run on a local copy on port 8765.
- `python3 -m venv .venv`: the writing machine's Python has no venv pip support; installed with uv, ran pytest (27 passed), the evaluation, `npm ci` and `npm run build`.
- `check.py` reports the missing live demo line for this project; left as it is, because there is no live demo.

## Pictures
- pending; they need a running copy

## Unsure
- none
