# agent-runtime-isolation-reviewer

![review screen](docs/screenshot.png)

A reviewer for the compute layer of a platform that hosts and deploys AI agents. It reads one row per compute pool and checks what an infrastructure engineer owns: is untrusted agent code isolated in a microVM instead of a shared-kernel container, is its network egress limited, do cold starts meet their target, does the pool run in more than one region, are image builds cached, and are deployments durable workflows that survive a crash. A language model explains each problem in plain words; it never decides whether something is a problem, and nothing changes until a person approves it.

**Live:** https://agent-runtime-isolation-reviewer.demo.tanglement.ai. All data is synthetic (made-up compute pools).

## Try it in three minutes

1. Press **Analyze the sample**. Six pools load and nine problems appear, ranked by a computed priority. Press **Explain** on any card: the label says which model wrote the sentence.
1. Find **Untrusted code in a shared-kernel container** on internal-tools. Type a name, press **Approve**, then **Apply (simulated)**. The finding disappears and the Audit tab shows two hash-chained entries. Press Apply before Approve on another card: it is refused.
2. Open the same finding on agents-sandbox. A microVM adds 150 ms to every start, which would push its 120 ms cold start past the 250 ms target, so approval is blocked and the reason is shown.
3. Pick the **edge cases** sample: a pool at exactly 100 ms can move to microVMs (it lands exactly on the target), a cold start of 251 ms against 250 is a finding, and exactly 20 image layers is allowed.
5. Open the **Eval** tab: per-rule precision and recall against hand-written answer keys, and whether every proposed fix really clears its finding without creating a new one.
6. Or paste your own list as JSON on **Bring your data**.

## Why it is built this way

- Code decides, the model narrates. Rules, priorities and gates are plain tested functions. The model's reply is shown only if every number in it appears in the facts; otherwise a template is shown and the label says so.
- Isolation, start-up time and egress are measured properties checked by plain rules, not opinions from a model.
- Fixes interact: a safer isolation level costs start-up time, so the gate refuses the change that would break another target.
- A fix is only offered if it verifies: the patched list is re-run through the same rules and must clear its finding without creating a new one.
- The demo runs with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/agent-runtime-isolation-reviewer
pip install -e ".[dev]"
uvicorn runtimegate.api:app --port 8030      # open http://127.0.0.1:8030
pytest -q
python -m runtimegate.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model explanations.

## Technical details

- **Input.** A JSON list of pools: `name`, `isolation` (container, gvisor or firecracker), `runs_untrusted`, `cold_start_ms`, `cold_start_slo_ms`, `egress_policy` (open, allowlist or none), `regions`, `image_layers`, `build_cache`, `durable_deploys`.
- **Rules** (`engine.py`): `RT-ISO-001` untrusted code in a container, `RT-NET-001` untrusted with open egress, `RT-COLD-001` cold start above target, `RT-REG-001` single region, `RT-BLD-001` more than 20 layers without a build cache, `RT-ORCH-001` deployments not durable. Priority is severity times 10.
- **Gate.** Moving a pool to microVMs cannot be approved if the extra 150 ms start time would break the pool's cold-start target.
- **Model path.** One call per finding to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 60, visitor id forwarded. On a gateway error, an offline tier, or an ungrounded reply, the template is used.
- **Session state** is in memory (200 sessions, least recently used evicted). The audit log is a SHA-256 chain per session. Uploads are capped at 200 KB and 500 rows; the UI renders text with `textContent` only.
- **Eval** (`evaluate.py`, report in `eval-report.md`): three lists (main, clean, hold-out with exact limits); per-rule precision, recall and F1; fix re-verification. Floors: F1 0.95, fixes 100 percent. The tests also break a rule on purpose to prove the eval fails.
- **Limits.** Pool properties are inputs, not measured from a running cluster. No Firecracker, Kubernetes or Temporal is run. Fixes are simulated changes to the list.
- **Stack.** Python 3.11, FastAPI, a single static page. One container, `$PORT`, `GET /health`, 192 MB.
