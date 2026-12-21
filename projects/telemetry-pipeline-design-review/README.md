# telemetry-pipeline-design-review

![review screen](docs/screenshot.png)

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A review desk for the architecture of a multi-tenant log and metrics platform that several engineering orgs change at the same time and that AI agents help draft. It reads one row per design record (an ingest quota change, a Kafka topic migration, a Kubernetes rollout) and checks what a principal architect would check before it ships: were build, buy and open-source options compared before a stack was picked, are there targets for ingest rate, consumer lag, availability and cost, is each tenant's data path isolated, was an AI-drafted design reviewed by a person, does the release go out as a reviewed Git change with a rollback, and has the architect signed off. A change that touches four or more orgs goes to the Technical Leadership Committee instead of one approver. A language model explains each problem in plain words; it never decides whether something is a problem.

**Live:** https://telemetry-pipeline-design-review-demo.tanglement.ai. All data is synthetic (a made-up telemetry platform).

## Try it in three minutes

1. Press **Analyze the sample**. Six designs load and eleven problems appear, ranked by a computed priority. Press **Explain** on any card: the label says which model wrote the sentence.
2. Find **AI-drafted design not reviewed by a person** on the log-parser spike. Type a name, press **Approve**, then **Apply (simulated)**. The finding disappears and the Audit tab shows two hash-chained entries. Press Apply before Approve on another card: it is refused.
3. Open **Release ready without architect sign-off** for the per-tenant topic migration. It affects five orgs, so approval is blocked with the reason: the committee decides, not one approver. The alert-routing rollout (three orgs) can be approved.
4. Pick the **edge cases** sample: exactly three options compared is fine, four orgs is already a committee matter.
5. Open the **Eval** tab: per-rule precision and recall against hand-written answer keys, and whether every proposed fix really clears its finding without creating a new one.
6. Or paste your own list of designs as JSON on **Bring your data**.

## Why it is built this way

- Code decides, the model narrates. Rules, priorities and gates are plain tested functions. The model's reply is shown only if every number in it appears in the facts; otherwise a template is shown and the label says so.
- The review process is the product: options, targets, tenant isolation, delivery and sign-off are checked the same way for every design, whatever the stack.
- Agents propose, people own. A design drafted by an AI agent is a finding until a person reviews it.
- A fix is only offered if it verifies: the patched list is re-run through the same rules and must clear its finding without creating a new one.
- The demo runs with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/telemetry-pipeline-design-review
pip install -e ".[dev]"
uvicorn tpreview.api:app --port 8030      # open http://127.0.0.1:8030
pytest -q
python -m tpreview.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model explanations.

## Technical details

- **Input.** A JSON list of design records: `name`, `orgs_affected`, `stack_chosen`, `options_compared`, `nfr_targets`, `tenant_isolation`, `agent_drafted`, `human_reviewed`, `gitops_delivery`, `rollback_plan`, `release_ready`, `arch_approved`.
- **Rules** (`engine.py`): `TP-OPT-001` stack chosen with fewer than three options compared, `TP-NFR-001` no ingest, lag, availability or cost targets, `TP-TEN-001` tenant data path without isolation, `TP-AGT-001` AI-drafted and not reviewed, `TP-REL-001` release ready without sign-off, `TP-GIT-001` release not delivered as a reviewed Git change, `TP-ROLL-001` release ready without a rollback plan.
- **Gate.** A release that touches four or more engineering orgs cannot be approved here; it needs the Technical Leadership Committee. The fix for an unsigned release is to hold it, never to mark it approved.
- **Model path.** One call per finding to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 60, visitor id forwarded. On a gateway error, an offline tier, or an ungrounded reply, the template is used.
- **Session state** is in memory (200 sessions, least recently used evicted). The audit log is a SHA-256 chain per session. Uploads are capped at 200 KB and 500 designs; the UI renders text with `textContent` only.
- **Eval** (`evaluate.py`, report in `eval-report.md`): three lists (main, clean, hold-out with exact limits); per-rule precision, recall and F1; fix re-verification. Floors: F1 0.95, fixes 100 percent. The tests also break a rule on purpose to prove the eval fails.
- **Limits.** The designs are summarised as flags, not parsed from documents. Fixes are simulated changes to the list.
- **Stack.** Python 3.11, FastAPI, a single static page. One container, `$PORT`, `GET /health`, 128 MB.
