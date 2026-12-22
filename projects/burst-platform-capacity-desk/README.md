# burst-platform-capacity-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://burst-platform-capacity-desk-demo.tanglement.dev

![burst table before and after the changes](docs/screenshot.png)

When payment traffic jumps several times over in minutes, one layer of the platform breaks first and the others queue behind it. This desk shows which one and what to change, turns a short service spec into infrastructure code, and shortens a slow delivery pipeline. All numbers are invented, and no language model is used.

## Try it
1. Leave **Scenario** on **payday** and press **Run the burst**. The CockroachDB ledger is saturated because 46% of writes land on one range. After the listed changes every layer is under the saturation line.
2. Pick **outage-retry-storm** and press **Run the burst**. Scaling limits are reached, and the desk tells you to shed load and cap retries.
3. Press **Render and check**. The spec becomes a Terraform module call and the same call in Pulumi, and the policy checks pass.
4. In the spec, change `"owner":"ledger"` to `"owner":"ops"` and press **Render and check** again. The **owner-known** check fails and the policy is refused.
5. Press **Optimise the pipeline**. The critical path drops from 30.8 to 9.6 minutes through caching and sharding.

## Why it is built this way
- Load divided by capacity, per layer, is enough to find the binding limit. It is a model, not a cluster simulation.
- A single hot key, too few consumers for the partitions, and a full cache fail differently, so each has its own rule.
- Product teams write the spec and the platform owns the modules behind it, so policy is checked before anything is applied.
- Only the stages on the longest path are worth speeding up, so shards are sized from a time target.

## Technical details
- Python 3.11, FastAPI, one static page, no database.
- `capacity.py` (burst model and plan), `iac.py` (spec, policy, renderers), `ci.py` (critical path and sharding).
- API: `GET /api/burst`, `POST /api/spec`, `GET /api/ci`, `GET /health`.
- Tests (pytest) cover the model, the policy checks, the pipeline plan and the API.
- Not included: a real cluster or cloud account. Nothing is applied.

```sh
docker build -t burst-platform-capacity-desk . && docker run -p 8080:8080 burst-platform-capacity-desk
```
