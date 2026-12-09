# pcb-netclass-review-desk

![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg) ![FastAPI](https://img.shields.io/badge/FastAPI-API%20%2B%20page-009688.svg) ![Tests](https://img.shields.io/badge/tests-pytest-brightgreen.svg)

**Live:** https://pcb-netclass-review-desk.demo.tanglement.ai

Reviewing an auto-routed circuit board. Every net belongs to a class (power, differential pair, high voltage, signal) with rules for width, spacing, via count and length matching. The page draws the board, circles each violation, and shows the fix as a diff you can approve. All boards are invented.

![A violation selected on the board with its fix diff](docs/screenshot.png)

## Try it (about three minutes)

1. The first violation is already selected. The green line on the board and the diff below it show the change. Press **Approve fix**.
2. Pick **width 3V3_RAIL**. Widening it would hit its two neighbours, so no fix is offered and the page says why.
3. Press **Suggest a class for VIN_48V**, then **Approve class**. A new spacing violation appears: it was there all along, unchecked because the net had no class.
4. Press **Explain the risk** on any violation. The page says whether a model wrote the text or the checker did.
5. Press **Run eval** to see how many planted faults are caught and fixed, per rule.

## Why it is built this way

- **Code decides, the model assists.** Violations and fixes come from geometry. The model suggests a net class and explains a risk.
- **A fix has to prove itself.** Each candidate change is applied to a copy of the board and every rule is run again. If the violation remains, or a new one appears, the fix is not offered.
- **The model cannot loosen a safety rule.** A net whose name states a high voltage keeps the high-voltage class whatever the model says. An explanation containing a number the checker did not measure is thrown away.
- **A person approves.** Nothing changes on the board without a click, and each change is listed.

## Run it locally

```bash
cd projects/pcb-netclass-review-desk
pip install -e ".[dev]"
uvicorn pcbreview.api:app --port 8080   # http://127.0.0.1:8080
pytest -q
PYTHONPATH=src python -m pcbreview.evalrun   # planted-fault eval, no model needed
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to turn the model on.

## Technical details

| Piece | File |
| --- | --- |
| Board data and net classes | `src/pcbreview/board.py` |
| Rule checks: width, segment-to-segment clearance, via count, pair length skew | `src/pcbreview/rules.py` |
| Fix candidates (widen, slide a run, length-matching detour) and their verification | `src/pcbreview/fixes.py` |
| Model use and the guards on it | `src/pcbreview/assist.py` |
| Planted-fault eval and release gate | `src/pcbreview/evalrun.py` |
| API and page | `src/pcbreview/api.py`, `src/pcbreview/static/index.html` |

The API keeps no session: the page sends the list of approved steps and the server replays them, refusing any fix that does not verify.

Limits: traces are polylines on two layers; pads, copper pours, impedance and thermal rules are not modelled, and the rule values are illustrative. The eval boards are simple parallel routes, so its numbers show the checker does what it claims on those cases, not that it would on a production board.
