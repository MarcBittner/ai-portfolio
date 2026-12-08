# auth-platform-failure-mode-explorer

![failure injected into the dependency map with blast radius and error-budget burn](docs/screenshot.png)

A failure-mode explorer for an authentication and identity API platform: the system behind sign-in, single sign-on, session refresh, token verification and permission checks. Inject a failure (an identity provider goes down, a signing key rotation outruns the caches, one tenant storms the rate limiter, the session store or the primary database fails over) and see the simulated blast radius per request type and per tenant, how much of the monthly error budget it spends, and which change cuts that most. An agent diagnoses seeded incidents from telemetry and links every claim to its evidence. Nothing changes until a person approves it. A last panel answers a newer question: what may an AI agent identity do, and how does that narrow while the platform itself is degraded?

**Live:** https://auth-platform-failure-mode-explorer.demo.tanglement.ai · six fictional tenants, generated telemetry, simulated actions; nothing touches a real system.

## Try this (about three minutes)

1. **Inject a key rotation.** Every tenant loses 35% of requests for ten minutes: 33% of traffic, 77% of the monthly error budget (4.3 minutes at 99.99%). The dependency map marks the signing keys; the tables show which request types and tenants are hit.
2. **Fix it, with approval.** "Publish the new key one cache TTL before signing with it" is proposed, its checks and assumption are shown, a person approves, and it runs in simulation. The page re-runs the model: failing requests go to 0%. Executing without an approval is refused, and the audit log records the refusal.
3. **Diagnose a rate-limit storm.** The agent first asks whether customers are really failing, then tests five explanations against the telemetry. One passes all three of its checks. Each `[E#]` chip opens the query and the number behind the claim. The recommendation shows the budget burn before and after, with the runbook section it came from.
4. **Diagnose a false alarm.** A canary probe fails in one region while customer error rate and logins are healthy: the verdict is "no action" and nothing is proposed.
5. **Agent access under failure.** A billing agent may write invoices for its own tenants; tick "auth platform degraded" and the same request is denied, because agents become read-only while the platform recovers.
6. **Eval.** Root-cause accuracy per incident class over generated variants, broken evidence links, mitigation value and policy decisions.

The other failures (identity provider outage, session store failover, database failover) are in the dropdown. The database failover shows what a cache buys: the five-minute permission-check cache is outlasted by a seven-minute failover, and raising it to fifteen minutes absorbs it.

## Why it is built this way

- **Code decides, the model narrates.** The blast radius, budget burn, diagnosis and policy decisions come from tested code. The model writes one sentence, and its text is thrown away if it contains a number that is not in the computed facts.
- **Mitigations are simulated, not asserted.** Each one changes the model (a cache TTL, a failure scope, a fallback share) and the table shows the re-run. Every mitigation states the assumption it rests on.
- **Failures are dependency questions.** A request type survives a failed component only if it can use a cache, a fallback or a partial path. The map and the tables make that visible per tenant.
- **Unsure means escalate.** If no explanation is confirmed by all its checks, or two are, the agent says so instead of choosing.
- **Changes are gated.** Propose, pre-check, approve, execute, audit; approvals are per session.
- **Labelled model tier.** When the shared gateway answers from its small CPU model the page says so; when it cannot answer or the answer fails the number check, rules write the note and the page says that.

## Run it locally

```bash
cd projects/auth-platform-failure-mode-explorer
./run.sh setup
./run.sh demo     # all six incidents in the terminal
./run.sh serve    # http://127.0.0.1:8057
./run.sh test
./run.sh eval
```

Set `LLM_GATEWAY_URL` to use the shared model gateway; without it everything runs offline.

## Technical details

- Python 3.11, FastAPI, pydantic; one static page with inline SVG, no build step, no database. The server keeps only approvals and an audit log per session (300 sessions). Container: `Dockerfile`, `$PORT`, `GET /health`, 256 MB.
- `topology.py`: eleven components in five layers, seven request types with traffic weights, six tenants with their identity provider. Each request type lists its dependencies with a mode: `hard`, `cached:<minutes>`, `partial:<share served>` or `optional`.
- `sim.py`: for one failure (component, failed share, duration, tenant scope) and optional mitigations, computes per-request-type availability per tenant, the failed share of traffic, and budget burn (failed share times minutes, against 4.32 minutes for 99.99% over 30 days). Mitigations can scale the failed share or the duration, narrow the scope to one tenant, or change a dependency mode.
- `telemetry.py`: sixty one-minute series per incident (error rate, per-request-type success, IdP upstream errors, unknown-key errors, 429s and top-tenant share, session and database connection errors, canary), events (including an unrelated deploy as a decoy) and logs. Success and error series are produced from `sim.simulate`, so the metrics cannot disagree with the model. Onset and noise vary with a seed.
- `agent.py`: read-only tools (metric ratio, drop, steady, above; events; logs) that each store an evidence record with its query and result. Five hypotheses with three checks each; a cause is accepted only when exactly one hypothesis passes all of its checks. Recommendations come from the failure's mitigations, re-simulated, with the best-matching runbook section from a BM25 index of eight sections.
- `policy.py`: deny by default for agent identities; rules in order: unknown identity, unknown action, scope, tenant boundary, degraded platform (read-only), human approval for key changes, allow.
- `llm.py`, `explain.py`: client for the shared gateway (`LLM_GATEWAY_URL`, `POST /v1/chat/completions`), visitor id forwarded; a busy 429 is retried, hourly or daily limits are final; `fallback` and `offline` tiers are labelled. A reply is kept only if every figure in it appears in the facts.
- `evaluate.py`: six incident classes (five failures and a false alarm), twelve variants each. Gate: accuracy at least 0.95 per class, no broken evidence link, every mitigation lowers simulated budget burn, all eight policy samples decided as expected. The generators were written alongside the agent, so this is a regression guard, not a benchmark; telemetry is synthetic and the thresholds are tuned to it. A real deployment would read Prometheus, the log store and the deploy system through the same tool interface.
- Limits: the simulation is a small deterministic model (no queueing, retries or partial dependency failures beyond the stated modes); it is for reasoning about structure, not for predicting a real platform's numbers.
