# Claims

- "Code computes the tier and the price." | src/msp_offer/pricing.py:26 | local walk of the samples
- "The limit: the patterns match words, not meaning." | src/msp_offer/runbook.py:49 | "There is no off-site copy" added to a Silver runbook still gave Silver; "Immutability is not enabled" still gave Silver
- "The description is written from computed facts, not from the runbook text." | src/msp_offer/ai.py:20 | read the code: the facts string holds tier, targets, retention, immutability and price
- "Template text is labelled as a template." | src/msp_offer/llm.py:20 | local app without a gateway showed "deterministic template (no gateway configured)"
- "Press **Runbook that tries to promote itself**. The text asks to be classed as Gold, and it stays Bronze." | src/msp_offer/samples.py:1 | local walk: "supports Bronze"

## Not run

- `./run.sh setup`: this machine's python3 cannot make a venv, so the same venv and `pip install -e ".[dev]"` were made with uv. `test` (25 passed), `eval` and `serve` were run through run.sh.
- No live address answers: it redirects to the source folder and the project is in scripts/not-live-demos.txt. The Try it steps were done on a local server.

## Pictures

None: there is no live demo to take them from.

## Unsure

Nothing.
