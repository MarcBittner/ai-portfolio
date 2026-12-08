# gpu-cluster-incident-assistant

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![The verdict for a GPU that fell off the bus](docs/screenshot.png)

When a multinode training job slows down or hangs, someone has to say where the fault is and who owns it: the customer's job, the platform's own configuration, or the hardware provider. This app does that from the raw evidence an engineer would collect (kernel logs, `nvidia-smi`, InfiniBand counters, NCCL debug output, `nccl-tests` results, the job's environment and the switch topology). It names the failing node and component, says who owns the fault, shows the lines that prove it, proposes the fix, and drafts the customer update and the provider ticket.

**Live:** https://gpu-cluster-incident-assistant.demo.tanglement.ai. All data is synthetic: a 16-node, 128-GPU reserved cluster running one 4-node job.

## Try this (about 3 minutes)

1. Open the live page. The first incident (a GPU that fell off the PCIe bus) is already analysed: owner **provider**, node and GPU named, the exact kernel lines shown.
2. Scroll to *Proposed changes*. The third option, a rolling reboot of a whole leaf switch, is **blocked**: it touches 50% of the cluster and the limit is 25%.
3. Approve the first change, then apply it. Apply is refused until someone approves. The apply is simulated; nothing is touched.
4. Under *Messages*, press **Rewrite with the model**. A small model rephrases the customer update. The page shows which model tier answered, and rejects the text if it states a number the code did not compute.
5. Open **Audit**, then **Eval** (70 cases, per-kind scores, pass/fail gate).
6. Pick the other incidents. *placement* is "ours", *env* is the customer's own job script, and *healthy* must come back as "no fault, do not escalate".

## Why it is built this way

- **Code decides, the model narrates.** Localisation, attribution and every number come from tested parsers and rules. A model that is wrong about a node id or a bandwidth figure costs a customer's trust, so its text is checked against the computed facts and replaced when it strays.
- **Attribution is the product.** The three owners need different next steps. A provider fault gets an evidence bundle and an RMA or maintenance request; a placement fault gets a requeue; a customer-config fault gets a corrected script and no ticket.
- **Changes are proposed, not made.** Each carries its command (Slurm, Ansible, a ticket call), its blast radius, an approval step and an audit entry.
- **Honest labels.** The model runs through the portfolio's shared gateway. When a small fallback model or the offline text answers, the page says so.
- **The eval cannot pass by memorising.** Each run injects a different fault location (node, GPU, port) and the answer key is the injection, not the analyser's output.

## Run locally

```bash
cd projects/gpu-cluster-incident-assistant
pip install -e ".[dev]"
pytest -q                          # 43 tests
python -m gpu_incident.evaluate    # offline eval, exits 1 under the floor
uvicorn gpu_incident.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions` to enable the model rewrite. Without it the app is fully functional with the deterministic text.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, stdlib HTTP client. No database: state is in memory per browser session (200 sessions kept). Container is non-root, runs from a read-only root filesystem, 256 MB.
- **Evidence and generator** (`fixtures.py`): seven incident kinds (`xid79`, `ecc`, `ib_flap`, `thermal`, `placement`, `env`, `healthy`). Each generator injects one fault with seeded variation and returns raw text blobs; `truth` is kept apart and only the eval reads it. `healthy` carries benign noise (nine corrected ECC events, a few IB symbol errors) so the analyser must not over-alert.
- **Analyser** (`analyse.py`): parses `NVRM: Xid` lines (79 fell off the bus; 48/63/64/94/95 uncorrectable ECC and row-remap failure), thermal throttle with at least 85 C, IB link-down count of 3 or more or 500+ symbol errors per hour, NCCL falling back from `NET/IB` to `NET/Socket` with the `NCCL_IB_DISABLE` evidence, and leaf-switch placement behind a 3:1 spine when bus bandwidth is under 85% of the 360 GB/s expected. A hardware or transport finding suppresses the placement finding, so blame is not double-counted. Bus bandwidth is the median of the 8 GiB `nccl-tests` runs.
- **Actions** (`actions.py`): blast radius is nodes touched over 16; above 25% the action is blocked and cannot be approved. Approve then apply, in that order, each logged with actor and time.
- **Drafts** (`drafts.py`): the customer message and provider ticket are templates over the computed facts. The model rewrite goes through `POST /v1/chat/completions` on the gateway with `temperature: 0`, 110 tokens. The check rejects any number not present in the facts, text that omits the measured bandwidth or the computed shortfall, a number presented as the shortfall that is not the computed one, any text that does not name the owner, and anything over 700 characters. It checks numbers and ownership, not every claim, which is why the deterministic text is always shown beside the label; a rejected text is returned for inspection but not shown as the answer. Per-cause runbook steps and a Prometheus alert rule (DCGM and node_exporter metrics) are produced for the L1 tier.
- **Gateway behaviour:** 429 (queue full) is retried up to four times with the server's `Retry-After`. On startup the app asks for each seed incident once so first visitors hit the gateway cache.
- **Eval** (`evaluate.py`): 7 kinds x 10 seeds = 70 cases, seven metrics (node, component, attribution, cause, no extra findings, oversized option blocked, ticket only for provider faults), floor 0.95. The data is synthetic and written alongside the rules: this is a regression gate and localisation check, not a measure of accuracy on real clusters.
- **API:** `GET /health`, `GET /api/incidents`, `GET /api/incidents/{id}/evidence`, `POST /api/incidents/{id}/analyze`, `POST /api/incidents/{id}/narrate`, `POST /api/actions/{id}/approve`, `POST /api/actions/{id}/apply`, `GET /api/audit`, `GET /api/eval`.
- **Deploy:** `scripts/deploy-oracle.sh gpu-cluster-incident-assistant` from the repo root.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
