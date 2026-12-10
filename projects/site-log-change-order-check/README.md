# Site log against change order

**Live demo: https://site-log-change-order-check.demo.tanglement.ai**

A construction job records what was built in a daily log and what will be paid for in a change order. When the two disagree, either work goes unpaid or the owner is billed for something nobody can show.

This app reads both, compares the quantities, and shows the exact lines behind every mismatch.

## Try it (about two minutes)

1. The page opens on **Harbor Point**, already checked. 22 sheets of drywall were hung that the change order does not cover, and 70 feet of conduit are billed that the log does not support.
2. Click any finding. Its lines light up in the change order and in the daily log.
3. Press **Approve change order** with a name and no reason. It is refused. Add a reason and it is recorded as an override.
4. Pick **Mill Street Lofts**. One entry says "22 boards" and never says drywall. A model is asked which line it belongs to, and the screen says which model answered. If it is unsure or unavailable, the entry is flagged for a person.
5. Edit any number in the log and check again.
6. Under **Test the rules**, run the labelled cases, then switch one rule off and watch them fail.

All data is synthetic.

## Why it is built this way

- A superintendent has to be able to check an answer in seconds, so every finding points at its source lines.
- Money and quantities come from code. The model never reads a number or does arithmetic.
- The model has one small job: matching a vaguely worded entry to a line. It can only pick from lines the code offers.
- A person signs off.

## Technical details

Python 3.11, FastAPI, one static page. State is in memory.

| Path | What it holds |
| --- | --- |
| `src/sitelog/reader.py` | Parses the change order and the log; asks the model about entries that name no material |
| `src/sitelog/check.py` | The eight checks, each with source line numbers |
| `src/sitelog/evals.py` | Labelled cases and a gate on recall, precision and source lines |
| `src/sitelog/api.py` | Check, sign off, all-jobs view, health |
| `src/sitelog/llm.py` | Client for the shared free model gateway |

Run it:

```bash
cd projects/site-log-change-order-check
pip install -e ".[dev]"
uvicorn sitelog.api:app --port 8080   # set LLM_GATEWAY_URL to use a model
pytest -q
python -m sitelog.evals                 # exits 1 below the gate
```

Limits: the change order uses a fixed three-column format, and the material list covers six trades. A real product would read these from the estimate and from photos or voice notes sent from the field.
