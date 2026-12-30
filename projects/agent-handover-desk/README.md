# Agent handover desk

Picks the first back-office task a management company should hand an AI agent, trials it on drafts a person
approves or corrects, and lets the agent act only when that record allows it. A check-in note comes out of the
same figures.

Every company, case and figure is invented. No language model is called: the drafts are written in advance,
some of them wrong on purpose.

**Live demo: [agent-handover-desk.demo.tanglement.ai](https://agent-handover-desk.demo.tanglement.ai)**

## Try it

1. Note which account is flagged at risk.
2. In the ranking, press **Write the rule** on violation letters and watch it move.
3. Approve every invoice draft, including the wrong ones: the agent stays at drafts.
4. Restart, correct the wrong drafts, and it may act with a sampled check.

## How it works

- `engine.py` computes the ranking, the level and the note from the reviewer's calls; the server stores nothing.
- A step up needs six reviews, at most two corrections, no wrong draft approved, a written rule and a mistake
  cost below high.
- Limits: the right answer to each draft is fixed in `content.py`; a real desk would get it from a second
  reviewer or an audit sample. The thresholds are examples, not measured values.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn handoverdesk.api:app --app-dir src --port 8080
```
