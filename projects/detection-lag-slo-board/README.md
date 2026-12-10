# Detection lag SLO board

A security monitoring service can be fully up and still be blind: the events arrive, wait in a queue, and no rule looks at them for twenty minutes. This board gives every customer an objective (all log sources reporting, detections under 5 minutes behind), opens an incident when the error budget burns too fast, and lets a fix through only after it has been replayed against the pipeline and a named person approves it.

**Live:** https://detection-lag-slo-board.demo.tanglement.ai

All customers, events and incidents are fictional. Every production action is simulated.

![The board after one customer floods the shared queue](docs/screenshot.png)

## Try it (about 3 minutes)

1. The page opens on *One customer floods the shared queue*. One noisy customer has pushed everyone's detections behind.
2. Click **Run triage**. The rules give a verdict, a model gives its own, and the evidence it rests on lights up.
3. Click **Double the parser replicas**. Blocked: the replay shows it does not help. Click **Purge the backlog**. Blocked: it would throw away events nobody has checked.
4. Click **Move the noisy customer to its own consumer group**, type your name and approve. Lag recovers, and you get the post-incident review plus the alert rule, as Terraform, that would have caught it sooner.
5. Try *A log source goes quiet*. Lag reads zero, and the incident still opens.

## Why it is built this way

Uptime and request latency miss the failure that matters here, so the indicator is the age of the oldest unchecked event, per customer. Silence counts against the same budget, because a connector that stops sending makes lag look perfect.

A model should not decide what happens to a customer's events. Code computes the burn rates, holds the verdict and runs the gate. The model adds a second reading that has to cite real evidence ids; when it disagrees or fails that check, the page says so and the rules stand.

## Run it

```bash
pip install -e '.[dev]'
uvicorn detlag.api:app --port 8080
pytest -q
```

Without `LLM_GATEWAY_URL` it runs on the rules alone and says so on the page.

## Technical details

| Part | File |
|---|---|
| Pipeline simulation: arrivals per customer and source, parse and detect capacity, queue lanes, four faults, six fixes | `src/detlag/sim.py` |
| Per-customer SLO (99.5%), multiwindow burn-rate paging (14.4x over 1h and 5m) | `src/detlag/slo.py` |
| Evidence, rules diagnosis, model prompt and reply validation, replay gate, review and Terraform output | `src/detlag/triage.py` |
| HTTP API | `src/detlag/api.py` |

Limits:

- The pipeline is a queue model, not a running Kafka or Kubernetes cluster. The numbers show how the controls behave, not how any real system performs.
- The rules were written alongside the four faults, so their agreeing with the faults proves nothing about real incidents.
- The Terraform is generated text for a Grafana alert rule; it has not been applied.
- Model calls go through an OpenAI-compatible gateway; the page shows which model and tier answered.
