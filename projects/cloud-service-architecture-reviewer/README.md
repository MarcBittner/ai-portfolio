# cloud-service-architecture-reviewer

![review screen](docs/screenshot.png)

A reviewer for the service inventory of a cloud platform on AWS. It reads one row per service and checks availability, recovery, service boundaries, observability, how much power an AI agent has, and cost. A language model explains each problem in plain words; it never decides whether something is a problem, and nothing changes until a person approves it.

**Live:** https://cloud-service-architecture-reviewer.demo.tanglement.ai. All data is synthetic (a made-up contract-management platform).

## Try it in three minutes

1. Press **Analyze the sample**. Eight services load and eight problems appear, ranked by a computed priority. Press **Explain** on any card: the label says which model wrote the sentence.
2. Open the **single-zone database** finding on `agreements-api`. Type a name, press **Approve**, then **Apply (simulated)**. The finding disappears and the Audit tab shows two hash-chained entries. Press Apply before Approve on another card: it is refused.
3. Pick the **edge cases** sample and look at the single-zone ledger: making it multi-AZ would add $11,000 a month, above the $2,000 per-change limit, so approval is blocked with the reason shown.
4. In the same sample the shared catalog database is read by three other services: blocked until there is a migration plan. The two-service case is not blocked.
5. Open the **Eval** tab: per-rule precision and recall against hand-written answer keys, and whether every proposed fix really clears its finding without creating a new one.
6. Or paste your own inventory as JSON on **Bring your data**.

## Why it is built this way

- Code decides, the model narrates. Rules, priorities, gates and fixes are plain tested functions. The model's reply is shown only if every number in it appears in the facts; otherwise a template is shown and the label says so.
- AI-friendly by design: the inventory records what role an AI agent holds on each service, and an admin role is a finding. The point is that agents get read access by default and write access only through a human-approved change.
- A fix is only offered if it verifies: the patched inventory is re-run through the same rules and must clear its finding without creating a new one.
- The demo runs with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/cloud-service-architecture-reviewer
pip install -e ".[dev]"
uvicorn csar.api:app --port 8030      # open http://127.0.0.1:8030
pytest -q
python -m csar.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model explanations.

## Technical details

- **Input.** A JSON list of services: `name`, `kind` (stateful or stateless), `multi_az`, `rpo_min`, `target_rpo_min`, `datastore`, `shared_with`, `alarms`, `dashboards`, `iac`, `ai_agent_role`, `monthly_usd`, `baseline_usd`.
- **Rules** (`engine.py`): `CS-HA-001` stateful service in one zone, `CS-DR-001` recovery point looser than target, `CS-BND-001` shared datastore, `CS-OBS-001` missing alarms or dashboards, `CS-AI-001` agent with admin role, `CS-IAC-001` not defined as code, `CS-COST-001` cost more than 40 percent over baseline. Priority is severity times 10 plus one per other service sharing a datastore.
- **Gates.** A multi-AZ change that adds more than $2,000 a month, and a datastore split with three or more other readers, cannot be approved.
- **Model path.** One call per finding to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 60, visitor id forwarded. On a gateway error, an offline tier, or an ungrounded reply, the template is used.
- **Session state** is in memory (200 sessions, least recently used evicted). The audit log is a SHA-256 chain per session. Uploads are capped at 200 KB and 500 services; the UI renders text with `textContent` only.
- **Eval** (`evaluate.py`, report in `eval-report.md`): three inventories (main, clean, hold-out with exact limits); per-rule precision, recall and F1; fix re-verification. Floors: F1 0.95, fixes 100 percent. The tests also break a rule on purpose to prove the eval fails.
- **Limits.** The fixes are simulated changes to the inventory, not API calls to AWS. Costs are inputs, not read from a billing export.
- **Stack.** Python 3.11, FastAPI, a single static page. One container, `$PORT`, `GET /health`, 192 MB.
