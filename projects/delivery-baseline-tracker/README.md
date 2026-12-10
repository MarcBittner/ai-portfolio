# delivery-baseline-tracker

![Team delivery baseline](docs/screenshot.png)

A new engineering manager is usually given the same job: work out how fast the team delivers today, then make it measurably better without missing the roadmap. This page computes cycle time, throughput and deploy frequency from a team's pull requests, highlights the stage where work sits longest, and sets two targets of at least 20 percent. A model can propose the targets; code checks them against the numbers and rejects the ones that are too small, too bold or about the wrong thing. When there is not enough history, or no stage stands out, it says so and gives no target.

**Live:** https://delivery-baseline-tracker.demo.tanglement.ai · all data is generated and fictional; adopting targets changes nothing outside the page.

## Try this (about three minutes)

1. **Operations tools team.** Read the three numbers: work waits longest for review. Press **Set targets**, read the checks and the plan, then adopt it.
2. **Team with a weekly release window** and **slow pipeline:** a different stage lights up and the plan changes with it.
3. **New team** and **No single bottleneck.** The page declines to set a target and says what to do first.
4. **Bad proposals.** Five wrong plans, such as blaming coding speed or counting lines of code. Each is rejected with the reason.

## Why it is built this way

- A baseline comes before a target, so the numbers are computed from the pull requests and never typed in.
- Waiting is usually the cheaper thing to fix, so coding time is never named as the bottleneck.
- The figures describe the team. The plan says not to use them to rank people.

## Run it locally

```bash
cd projects/delivery-baseline-tracker
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Measures** (six-week window): cycle time = median hours from first commit to release; throughput = merged pull requests a week; deploy frequency = distinct deploy days a week.
- **Bottleneck:** the largest stage other than coding, only if it is at least 1.2 times the next one and there are 20 or more pull requests.
- **Verifier:** right stage, exactly two of the three metrics, each at least 20 percent better and no more than double.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the rule's answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. The cases are authored for this repo, so it gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
