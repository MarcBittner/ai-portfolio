# ai-spend-key-desk

One desk for the person who owns IT and security at a small AI company: who holds which model API key, what it is spending, what to renegotiate, and whether someone who left can still get in.

All data is synthetic and in memory. Revocations are shown as the calls that would run; nothing is sent to any vendor.

**Live:** https://ai-spend-key-desk.demo.tanglement.ai

## Try this (about three minutes)

1. Press **Inside policy**. The agent reads the sentence, policy issues a scoped key with a limit and an expiry. Call the allowed model (200), then the other one (403).
2. Press **Needs approval**. A contractor cannot self-serve. Approve as the requester (refused), then as the project owner.
3. Press **Injection attempt**. The instruction is cut out before the model sees it, and the request goes to a human because it tried.
4. Read **Spend right now**: a retry loop on one key, keys still live after their owner left, an uncapped key, and savings from caching, batch and a smaller model.
5. Under **Offboard someone**, show the plan for `dev`. It includes a key made directly at a provider, which no gateway limit covers. Approve and run: zero live credentials, and `test call` on his keys now returns 401.
6. Under **Commit**, see why the recommended commit is the one that hurts least if demand drops, then **Draft the proposal**.
7. **First two weeks** is the work order that follows from the findings. **Run eval** shows the regression gate.

## Why it is built this way

- **Code decides, the model reads and drafts.** Permissions, amounts and findings are written rules. A value stated in the message beats the model's reading of it, and the page shows both.
- **Model text is checked.** A vendor email containing a figure that was never computed is thrown away and replaced by a template, with the reason shown.
- **Honest tiers.** Every model line says what answered. With no gateway the desk still works from rules and templates and says so.
- **Limits at the gateway.** A key has an owner, a project, allowed models, a monthly limit and an expiry. Offboarding ends with a check of what is still live, not with a ticked list.

## Run locally

```bash
cd projects/ai-spend-key-desk
./run.sh setup
./run.sh serve   # http://127.0.0.1:8061
./run.sh test
```

Set `LLM_GATEWAY_URL` for model reading and drafting.

## Technical details

- Python 3.11, FastAPI, one static page, no database; each browser tab gets its own copy of the data.
- `spend.py`: cost per row, spike detection (3-day mean above 2x the earlier median), caching, batch and model-size findings, commit choice by minimum worst-case overpayment across demand of 0.7x, 1x and 1.4x, renewal notice dates. Savings count only the largest fix per key.
- `agent.py`: instruction stripping, rule parser, model JSON validated field by field, policy decision. `offboard.py`: ordered revocation and live-credential check. `desk.py`: gateway check (401, 403, 429), approvals, audit log. `brief.py`: figure check on model text, two-week plan. `llm.py`: shared gateway client with labelled fallback.
- Prices, discount tiers and the 60% cache hit rate used for savings are illustrative assumptions, not any vendor's terms.
- The expiry date is recorded but there is no clock, so nothing expires during a visit.
- The eval is written to the rules and the planted data. It catches regressions in policy, detectors and offboarding; it does not measure a model.
- Container: non-root, `$PORT`, `GET /health`, 256 MB.
