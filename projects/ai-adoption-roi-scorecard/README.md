# ai-adoption-roi-scorecard

![review screen](docs/screenshot.png)

A scorecard for a lean engineering team that is adopting coding agents and wants the gains measured instead of assumed. It reads one row per team and checks five things: was a baseline recorded before agents were used, did delivery get faster while the defect rate got worse, does the agent spend exceed the value of the hours saved, are agents changing payment code without a review guardrail, and is the deal-alert data pipeline fresh enough. A language model explains each problem in plain words; it never decides whether something is a problem, and nothing changes until a person approves it.

**Live:** https://ai-adoption-roi-scorecard.demo.tanglement.ai. All data is synthetic (a made-up consumer travel-deals team).

## Try it in three minutes

1. Press **Analyze the sample**. Six teams load and six problems appear, ranked by a computed priority. Press **Explain** on any card: the label says which model wrote the sentence.
2. Find **Faster delivery with a worse defect rate** on deal-ingest (cycle time 6 to 4 days, defects 2.0 to 3.2 per 100 changes). Type a name, press **Approve**, then **Apply (simulated)**. The finding disappears and the Audit tab shows two hash-chained entries. Press Apply before Approve on another card: it is refused.
3. Open **Deal pipeline is staler than its target** for pricing-data: 200 minutes against a 30-minute target is more than four times over, so approval is blocked until an incident review. The 20-versus-15 case on deal-ingest can be approved.
4. Pick the **edge cases** sample: a defect rate exactly 25 percent above baseline is allowed, 2.51 against 2.0 is not; spend exactly equal to value is fine.
5. Open the **Eval** tab: per-rule precision and recall against hand-written answer keys, and whether every proposed fix really clears its finding without creating a new one.
6. Or paste your own team list as JSON on **Bring your data**.

## Why it is built this way

- Code decides, the model narrates. Rules, thresholds and gates are plain tested functions. The model's reply is shown only if every number in it appears in the facts; otherwise a template is shown and the label says so.
- AI where it measurably earns its keep: every agent-using team is compared with its own baseline on cycle time, defect rate and cost, so a workflow that does not pay for itself shows up as a finding.
- A fix is only offered if it verifies: the patched list is re-run through the same rules and must clear its finding without creating a new one.
- The demo runs with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/ai-adoption-roi-scorecard
pip install -e ".[dev]"
uvicorn roiscore.api:app --port 8030      # open http://127.0.0.1:8030
pytest -q
python -m roiscore.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model explanations.

## Technical details

- **Input.** A JSON list of teams: `name`, `ai_tool_use`, `measured`, `cycle_days`, `baseline_cycle_days`, `defect_rate`, `baseline_defect_rate` (per 100 changes), `quality_gate`, `agent_cost_usd`, `hours_saved` (per month), `touches_payments`, `guardrail_review`, `freshness_min`, `freshness_slo_min`.
- **Rules** (`engine.py`): `AI-BASE-001` agents without a baseline, `AI-QUAL-001` faster but defect rate above 1.25 times baseline with no quality gate, `AI-ROI-001` spend above hours saved times $100, `AI-SEC-001` agents on payment code without review, `AI-FRESH-001` pipeline older than its target. Priority is severity times 10.
- **Gate.** A pipeline more than four times staler than its target cannot be approved here; it needs an incident review first.
- **Model path.** One call per finding to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 60, visitor id forwarded. On a gateway error, an offline tier, or an ungrounded reply, the template is used.
- **Session state** is in memory (200 sessions, least recently used evicted). The audit log is a SHA-256 chain per session. Uploads are capped at 200 KB and 500 teams; the UI renders text with `textContent` only.
- **Eval** (`evaluate.py`, report in `eval-report.md`): three lists (main, clean, hold-out with exact limits); per-rule precision, recall and F1; fix re-verification. Floors: F1 0.95, fixes 100 percent. The tests also break a rule on purpose to prove the eval fails.
- **Limits.** Metrics are inputs, not read from a delivery system. The hourly value is a fixed $100. Fixes are simulated changes to the list.
- **Stack.** Python 3.11, FastAPI, a single static page. One container, `$PORT`, `GET /health`, 192 MB.
