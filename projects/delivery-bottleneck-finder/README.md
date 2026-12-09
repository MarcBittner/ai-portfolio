# delivery-bottleneck-finder

![Engineering delivery bottleneck finder](docs/screenshot.png)

A director of engineering is asked to raise delivery speed and predictability across many teams, and the first question is always the same: where does the time go? This page takes each team's median hours per stage (coding, review wait, CI, QA, release wait), names the one stage to fix first and sets a 90-day target. A model proposes; code recomputes the share of lead time and the target from the numbers and rejects a proposal that disagrees. A team whose waiting time is spread evenly gets no answer, because picking a stage would be a guess. Committing the targets is simulated.

**Live:** https://delivery-bottleneck-finder.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **Three teams, one quarter.** Press "Run it": Payments waits on review, Booking on CI, Growth on release. Each gets a different first move and a number to hit by day 90.
2. **One team stuck waiting for review** and **one stuck in CI and QA:** the same rule points at different stages.
3. **No single bottleneck.** The page declines and says what to look at instead.
4. **Bad proposals.** Five wrong plans (blaming coding time, a wrong share, a target too bold, a missing team, the wrong stage). Each is rejected with the reason.

## Why it is built this way

- Coding time is the work itself, so the rule looks for the waiting stage that holds work back.
- A target is a number recomputed from the data, so a manager can be held to it and an agent cannot inflate it.
- Fix one stage at a time: the effect shows up in the same weekly numbers.

## Run it locally

```bash
cd projects/delivery-bottleneck-finder
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rule:** bottleneck = largest non-coding stage; share = hours * 100 / total, rounded down; target = 60 percent of the stage, rounded down; two largest stages within 5 points means no answer.
- **Verifier:** all teams covered; stage, share and target equal the recomputed values.
- **Playbook:** each stage maps to a stated fix (review rota with AI first pass, pipeline parallelism, automated regression, daily automated release).
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
