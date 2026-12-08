# exchange-delivery-and-slo-console

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A delivery and reliability console for a low-latency, always-on trading backend. A release goes out in stages behind SLO gates and rolls itself back when a gate breaks. An incident agent investigates an alert from telemetry, runbooks and the Terraform plan, and every conclusion links to the evidence behind it. Anything that changes a system is proposed first and waits for a named approver. A language model writes the short plain-language notes; it never decides anything.

**Live:** https://exchange-delivery-and-slo-console.demo.tanglement.ai. All telemetry is synthetic and every action is simulated.

## Try it in three minutes

1. The page opens on **Matching engine release with a slower order book rebuild**. Press **Run rollout**. The release goes to 1% of traffic and passes; at 5% the p99 gate breaks and the release is rolled back with no human in the loop. The page shows how many orders saw the new version, against an all-at-once release that is noticed and rolled back by hand.
2. Press **Edge release that only fails under real load**. It passes 1% and 5% and is caught at 25%, which is why the stages exist. **Blue/green cutover with a response-schema mismatch** is caught in a shadow replay before any live order is touched. **Order-entry release with no regression** is promoted.
3. Open **Incident agent** and press **Investigate** on *Bad deploy*. The agent tests six hypotheses one check at a time, each with an evidence link you can open. It concludes, retrieves the matching runbook section, and proposes one action.
4. Press **Approve** with the name box empty: refused. Type a name and approve: the action runs (simulated) and a hash-chained audit entry appears.
5. Press **Probe failure during maintenance**: the agent finds the maintenance window, sees real order latency unchanged, and recommends no action. The *unknown slowdown* class in the incident list shows the agent declining to guess.
6. Press **Draft postmortem** for a blameless draft built from the timeline, with action items taken from the runbook. Open **Terraform plan review** (one safe plan, one that rebuilds a Kafka cluster and opens a security group) and **Eval**.
7. **Explain with model** on any result sends the facts to the shared free LLM gateway. The page shows which tier answered; if a number in the reply is not in the facts, the template is shown instead.

## Why it is built this way

- Code decides, the model narrates. Gate arithmetic, hypothesis scoring, runbook retrieval, plan rules and impact numbers are plain tested functions. The model only rewords a summary, and a reply is accepted only if every number in it is in the facts and it passes a blameless check.
- Evidence you can open. Every step the agent takes records an id such as `metric:p99_new` or `terraform:plan`. The id resolves through the same tool that produced it, so a conclusion cannot cite something that was not looked at.
- The agent can say "no action" and "I do not know". A planned-maintenance probe blip ends in no action; a slowdown that matches nothing ends as inconclusive, with no proposed change.
- Approval is part of the data flow, not a note on the screen. A mutating action has no execute path without a named approver, and each decision is chained by hash into an audit log, the same shape a regulated venue would want.
- Safe rollout is a measured thing. Exposure is orders served by the new version before rollback, compared with an all-at-once release under stated assumptions.
- The demo runs without any model. The eval and the tests never call one.

## Run it

```bash
cd projects/exchange-delivery-and-slo-console
pip install -e ".[dev]"
uvicorn exdelivery.api:app --port 8052      # open http://127.0.0.1:8052
pytest -q
python -m exdelivery.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written notes.

## Technical details

- **Telemetry** (`telemetry.py`). 90 one-minute points per scenario from a seeded generator: order p99, error rate, CPU, WebSocket connection use, Kafka consumer lag, settlement-gateway errors and latency, probe failures, replicas and autoscaler maximum, plus events (deploy, manual change, maintenance), log lines, alert history and a Terraform plan. Seven classes times five seeds, each seed with different timing and magnitude. A routine deploy an hour earlier is in every scenario as a decoy. `unknown_slowdown` has no matching cause on purpose.
- **Tools** (`tools.py`). Read-only: metric window statistics against a baseline with onset detection, deploys, manual changes, maintenance, log search, Terraform drift, alert history. `resolve(scenario, evidence_id)` re-runs the same tool for the evidence endpoint.
- **Agent** (`agent.py`). Six hypotheses, each a list of weighted support tests and exclusion tests. Score is the weight of tests that hold over the total; an exclusion that holds rules the hypothesis out. The best hypothesis at 0.7 or above wins; otherwise the result is inconclusive. The runbook section is the top BM25 hit (`runbooks.py`, k1 1.5, b 0.75) for the text of the supporting evidence, not for the hypothesis name.
- **Rollout** (`rollout.py`). Canary stages 1, 5, 25, 50, 100% with bake times of 12, 10, 10, 10, 15 minutes at 20,000 orders per minute, and a blue/green variant with a shadow replay of 6,000 orders before cutover. Gates per stage: minimum 1,000 orders judged (below that the gate holds), canary p99 at most 1.15x baseline and at most 40 ms, error delta at most 0.05 percentage points, error rate at most 0.10%. Noise shrinks with sample count, so a thin 1% stage can miss what 5% catches. The first failed gate rolls back; detection takes 3 minutes and rollback 1.
- **Actions and audit** (`actions.py`). One proposed action per actionable class (rollback, scale out, failover, Terraform re-apply, alert change). `decide` needs a name of at least two characters, refuses a second decision, and appends an entry whose hash covers the previous hash. State is per browser session, in memory, capped.
- **Plan review** (`planreview.py`). Rules over a plan summary: replace or delete of a stateful resource, ingress opened to 0.0.0.0/0, IAM action widened to `*`, deletion protection turned off, node group maximum more than doubling. Block, needs review or pass.
- **Postmortem** (`postmortem.py`). Impact is minutes over the 40 ms objective and estimated rejected orders from the error rate above baseline. The timeline comes from events and the detected onset; action items are the runbook follow-ups, typed detect or prevent. Approver names are never copied into it.
- **Model path** (`llm.py`). One call per note (70 tokens) to `{LLM_GATEWAY_URL}/v1/chat/completions` with the visitor id forwarded. On a gateway error, an offline tier, or a reply that adds a number or fails the blameless check, the template is shown and the label says so. The free gateway tier is a small CPU model, so replies are short.
- **Eval** (`evaluate.py`, report in `eval-report.md`). 35 seeded incidents with stored answer keys: root cause per class, runbook top-1, evidence ids that resolve, refusal without an approver, no action on the false alarm, four rollout decisions, plan verdicts, and the blameless check. The data is synthetic and written alongside the rules, so the scores show the harness and the regression gate working, not accuracy on real incidents. The tests break an answer key on purpose to prove the gate fails.
- **Limits.** Python, not Go: a production version of the rollout controller would be a Kubernetes controller driven by Prometheus queries and Argo Rollouts analysis; this shows the decision logic. No real cluster, Terraform or Kafka is touched.
