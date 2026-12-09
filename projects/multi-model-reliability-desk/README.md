# multi-model-reliability-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A reliability review for a backend that sends AI requests to several model providers. It answers three questions: how fast is the error budget burning, can the failover chain meet the objective inside the request deadline, and which organizations need a usage limit. Each problem is marked as a config change (fixed in the document and re-checked) or an operator action (paging, a customer conversation, dedicated capacity). A language model writes the short status note; it never decides what is wrong.

**Live:** https://multi-model-reliability-desk.demo.tanglement.ai. The service and its numbers are synthetic.

## Try it in three minutes

1. The page opens on a **provider outage**: 24 hours of traffic at 100,000 requests an hour with a 99.9% objective over 30 days. The error rate jumps in the last hours. The 1 hour burn rate is 17.0 and the 6 hour rate 13.5, so the fast-burn page fires; 57.5% of the budget is used.
2. Read the **failover timeline**. If the first provider waits out its 4 second timeout, the second would only finish at 6.2 seconds, past the 6 second deadline, and the third later still. Two of the three providers run on one vendor's platform, so they are counted as one: a fallback that fails together is not a fallback.
3. Three organization findings: one with no limit (a cap is proposed, never above 40% of capacity), one over its limit (a 429 with a retry time, tell the customer), one taking 47% of capacity (dedicated capacity).
4. Open **After the config fixes**: timeouts cut to 1.25 times each provider's p95 so every fallback gets a turn, and the limit set. The checks are run again on the fixed document: no config problems left. Operator actions stay listed.
5. Load **Single provider** (one provider cannot reach 99.9%: it shows the availability the next provider needs) and **Healthy service (control)**: no findings. **Bring your service** takes your own YAML; **Eval** scores the checks.

## Why it is built this way

- Code decides, the model narrates. Burn rates, budget use, chain availability and the timeline are plain tested arithmetic. The model's note is shown only if every number in it appears in the facts it was given; otherwise a template is shown, and the label says so.
- A page needs two windows: the 1 hour rate at 14.4 or more and the 6 hour rate at 6 or more. One bad hour alone does not wake anyone; a slow 24 hour burn at 1 or more opens a ticket.
- Failover is judged on time, not only on count. A fallback that starts after the deadline protects nobody, so timeouts are part of the review.
- Provider failures that share a platform are not independent, so availability is computed per family, not per provider.
- Limits are part of reliability: one organization with no limit can use the shared capacity and take everyone's service down.
- A config fix is only offered if it holds: it is applied to a copy, the checks are run again, and it must clear its finding without creating a new one.

## Run it

```bash
cd projects/multi-model-reliability-desk
pip install -e ".[dev]"
uvicorn reliab.api:app --port 8053      # open http://127.0.0.1:8053
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model-written notes.

## Technical details

- **Document.** One YAML file: `slo` (`target` percent, `window_days`), `traffic` (`requests_per_hour`, hourly `errors`, `budget_used_before_pct`), `providers` in the order they are tried (`availability`, `p95_ms`, `timeout_ms`, `family`), `deadline_ms`, `capacity_rpm` and `orgs` (`peak_rpm`, optional `limit_rpm`). Bad input is a 422 naming the problem; 100 KB cap.
- **Budget** (`checks.py`). Burn rate is the error rate over a window divided by the error rate the objective allows. Budget used is the share of the window's allowed errors already spent, plus what was spent before this data. Days left is the remaining budget at the current 6 hour rate. Findings: `BURN_PAGE`, `BURN_TICKET`, `BUDGET_LOW` (75% used). The windows are a simplified form of multi-window burn-rate alerting.
- **Chain.** Availability is one minus the product of the failure rates of the independent families, each counted at its best member. Independence between families is an assumption. Timeline: provider k starts when the earlier ones have timed out and finishes after its p95; it is useless if that is past the deadline. Findings: `CHAIN_AVAILABILITY` (the fix adds a provider with the availability the objective needs), `CHAIN_DEADLINE` (the fix picks the gentlest timeout multiplier of 1.5, 1.25 or 1.1 that lets every provider fit), `SHARED_FAMILY`.
- **Organizations.** `ORG_NO_LIMIT` (cap at 1.5 times the peak, never above 40% of capacity), `ORG_OVER_LIMIT`, `ORG_NOISY` (over 40% of capacity).
- **Fixes** (`engine.py`). Config findings carry a patch; each is applied alone and the checks re-run, then all together. Operator actions have no patch and are never counted as fixed.
- **Model path** (`llm.py`). One call per note (90 tokens) to `{LLM_GATEWAY_URL}/v1/chat/completions` with the visitor id forwarded. A gateway error, an offline tier or an ungrounded reply gives the template, labelled.
- **Eval** (`evaluate.py`). Three services with stored answer keys of exact finding codes (eight expected findings), one a control with none; precision, recall and fix verification each have a floor of 1.0, and the tests break a key and give the control a fault to prove the eval can fail.
- **Limits.** Python and synthetic hourly data, not a metrics backend. A production version would read burn rates from the monitoring system and drive the router's timeouts and limits through its API; here the decision logic is shown on its own.
