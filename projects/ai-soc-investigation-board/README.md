# AI-SOC investigation board

![Investigation queue, agent steps and evaluation](docs/screenshot.png)

An agent that investigates security alerts on its own, hands the uncertain ones to a person, and a board that shows whether the platform is fit to run in production. Everything is synthetic: 33 alerts built from 11 kinds of incident, each with a known right answer.

It answers three questions an engineering leader running a managed-detection platform has to answer:

1. **Can the agent investigate, and can a person overrule it?** Each alert gets six tool calls (asset, sign-in log, process tree, network flows, threat intel, change calendar), a score, a verdict and a confidence. Below the review threshold it goes to an analyst, who confirms or overrides it. Every override is stored as a new evaluation case.
2. **Is it ready to run in production?** An incident drill shows the error budget burning when the model provider is slow or the queue backs up, which alert pages the on-call, the runbook, and which mitigation actually stops the burn. A readiness gate is computed live from the same numbers.
3. **What does one investigation cost?** Model tokens by tier plus infrastructure, per investigation, per day and per month, with and without routing easy alerts to a small model.

## Try it (about three minutes)

1. **Investigate** tab: click the alert "Valid session token replayed from a new network". The agent finds nothing and calls it benign at low confidence, so it goes to an analyst. Ask for the model second opinion, then sign it as a threat.
2. Drag the review threshold down to 0.40. The evaluation table now shows three threats closed wrongly. At 0.60 it shows none, and the cost is more alerts for analysts.
3. **Production readiness** tab: run "Model provider is slow" with no mitigation (page), then with "Add investigation workers" (still burning), then "Fail over to the small model" (recovered). The readiness gate fails at threshold 0.40 and passes at 0.60.
4. **Cost** tab: change alerts per day and switch routing off.

## Why it is built this way

- **Code decides, a model comments.** The verdict comes from the tool evidence. The model gives a second opinion; if it disagrees, the alert goes to a person. It never closes anything.
- **The evaluation can fail.** Labels come from the scenario that generated each alert, not from the agent, and one incident type has no visible signal, so the agent misses it at a low threshold. That is the point of the threshold table.
- **Readiness is computed, not asserted.** A check passes or fails from the live evaluation, drill and cost numbers.

## Run it

```bash
pip install -e '.[dev]'
pytest -q
uvicorn socboard.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, one static page. No external service is required. `GET /health` for the container probe.
- `agent.py`: fixed tool order, weighted signal score, malicious at 1.5 points or more, confidence is distance from that line scaled to 0..1. `evaluate.py` sweeps review thresholds and counts automatic decisions that disagree with the label, separately counting threats closed as benign.
- `reliability.py`: SLO of 95% of investigations determined within 120 s, burn rate against that budget, page at 14.4x and ticket at 6x. Stage latencies are fixed with a repeatable spread, so results repeat; it is a model, not a benchmark. The kubectl and paging steps are described, not executed.
- `cost.py`: prices per million tokens, worker-second and per-query cost are assumptions at the top of the file. Tool calls are code and use no tokens; planning and summaries use the small model, the final write-up uses the large model only for alerts sent to analysts.
- `review.py` keeps the last 200 analyst determinations in memory. They reset when the container restarts.
- The model is reached through an OpenAI-style gateway set by `LLM_GATEWAY_URL`. Without it the page says no model answered and everything else works.
