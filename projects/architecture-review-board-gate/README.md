# architecture-review-board-gate

![review screen](docs/screenshot.png)

A gate for architecture decisions on a program that is built with AI coding agents. It reads one row per high-level design and checks what a principal architect would check before a release: were options compared before a stack was chosen, are there targets for performance, scalability, security and reliability, is regulated data encrypted and covered by retention rules, did a person review a design an agent produced, and has the architect signed off. A language model explains each problem in plain words; it never decides whether something is a problem.

**Live:** https://architecture-review-board-gate.demo.tanglement.ai. All data is synthetic (a made-up distribution program).

## Try it in three minutes

1. Press **Analyze the sample**. Six designs load and nine problems appear, ranked by a computed priority. Press **Explain** on any card: the label says which model wrote the sentence.
2. Find **Agent-generated design not reviewed by a person** on the order-orchestration spike. Type a name, press **Approve**, then **Apply (simulated)**. The finding disappears and the Audit tab shows two hash-chained entries. Press Apply before Approve on another card: it is refused.
3. Open **Release ready without architect sign-off** for the partner integration. It affects five workstreams, so approval is blocked with the reason: the Change Board decides, not one approver. The cold-chain release (three workstreams) can be approved.
4. Pick the **edge cases** sample: exactly three options compared is fine, four workstreams is already a Change Board matter.
5. Open the **Eval** tab: per-rule precision and recall against hand-written answer keys, and whether every proposed fix really clears its finding without creating a new one.
6. Or paste your own list of designs as JSON on **Bring your data**.

## Why it is built this way

- Code decides, the model narrates. Rules, priorities and gates are plain tested functions. The model's reply is shown only if every number in it appears in the facts; otherwise a template is shown and the label says so.
- Technology-agnostic: the rules look at how a decision was made (options, targets, data handling, review), not at which stack was picked.
- Agents propose, people own. A design or spike produced by an AI agent is a finding until a person reviews it.
- A fix is only offered if it verifies: the patched list is re-run through the same rules and must clear its finding without creating a new one.
- The demo runs with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/architecture-review-board-gate
pip install -e ".[dev]"
uvicorn arbgate.api:app --port 8030      # open http://127.0.0.1:8030
pytest -q
python -m arbgate.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model explanations.

## Technical details

- **Input.** A JSON list of designs: `name`, `stack_chosen`, `options_compared`, `nfr_targets`, `data_class` (internal or regulated), `encrypted`, `retention_defined`, `agent_generated`, `human_reviewed`, `rollback_plan`, `workstreams`, `release_ready`, `arch_approved`.
- **Rules** (`engine.py`): `AR-OPT-001` stack chosen with fewer than three options compared, `AR-NFR-001` no non-functional targets, `AR-DATA-001` regulated data not encrypted or without retention, `AR-AGT-001` agent-generated and not reviewed, `AR-REL-001` release ready without sign-off, `AR-ROLL-001` release ready without rollback plan. Priority is severity times 10, plus the number of workstreams for release findings.
- **Gate.** A release affecting four or more workstreams cannot be approved here; it needs the Change Board. The fix for an unsigned release is to hold it, never to mark it approved.
- **Model path.** One call per finding to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 60, visitor id forwarded. On a gateway error, an offline tier, or an ungrounded reply, the template is used.
- **Session state** is in memory (200 sessions, least recently used evicted). The audit log is a SHA-256 chain per session. Uploads are capped at 200 KB and 500 designs; the UI renders text with `textContent` only.
- **Eval** (`evaluate.py`, report in `eval-report.md`): three lists (main, clean, hold-out with exact limits); per-rule precision, recall and F1; fix re-verification. Floors: F1 0.95, fixes 100 percent. The tests also break a rule on purpose to prove the eval fails.
- **Limits.** The designs are summarised as flags, not parsed from documents. Fixes are simulated changes to the list.
- **Stack.** Python 3.11, FastAPI, a single static page. One container, `$PORT`, `GET /health`, 192 MB.
