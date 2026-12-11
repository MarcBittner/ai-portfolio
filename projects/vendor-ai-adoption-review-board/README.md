# vendor-ai-adoption-review-board

An intake queue for an Architecture Review Board that decides on new SaaS apps, vendors, acquisition integrations and AI tools. Each request is checked against written standards a security architect would set: was the app catalog checked before buying, does access go through SSO and SCIM, is customer data covered by a DPA and a no-training commitment, has an AI capability had an AI risk assessment, does the request have a catalog owner, and has the board approved go-live. A language model explains each finding in plain words; it never decides whether something is a finding.

**Live:** https://vendor-ai-adoption-review-board.demo.tanglement.ai. All data is synthetic (a made-up company's intake queue).

## Try it in three minutes

1. Press **Analyze the sample**. Six requests load and nine findings appear, ranked by a computed priority. Press **Explain** on any card: the label says which model wrote the sentence.
2. Find **AI capability without an AI risk assessment** on the coding-agent pilot. Type a name, press **Approve**, then **Apply (simulated)**. The finding disappears and the Audit tab shows two hash-chained entries, the record of the decision. Press Apply before Approve on another card: it is refused.
3. Open **Go-live requested without board approval** for the acquired CRM integration. It touches five integrations, so single-approver sign-off is blocked: the full board votes. The support chat LLM (three integrations) can be approved.
4. Pick the **edge cases** sample: exactly three catalog alternatives is enough; four integrations already needs the full board.
5. Open the **Eval** tab: per-rule precision and recall against hand-written answer keys, and whether every proposed fix really clears its finding without creating a new one.
6. Or paste your own intake list as JSON on **Bring your data**.

## Why this fits a security and enterprise architect role

- Standards as code: each guardrail (identity, data, AI use, ownership) is a small tested rule, so engineering and IT get the same answer every time and can see why.
- The board's three calls are explicit: approve, consolidate (a catalog alternative already exists) or decline. Wide-reaching requests are routed to the full board, not one approver.
- Third-party governance: every request needs a catalog owner, so the vendor inventory stays a single source of truth.
- AI adoption is reviewed like any vendor, plus a check of what the model can see and do, and whether the vendor may train on company data.
- Every decision lands in a tamper-evident audit log, the raw material for decision records and auditor questions.

## Why it is built this way

- Code decides, the model narrates. Rules, priorities and gates are plain tested functions. The model's reply is shown only if every number in it appears in the facts; otherwise a template is shown and the label says so.
- A fix is only offered if it verifies: the patched list is re-run through the same rules and must clear its finding without creating a new one.
- The demo runs with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/vendor-ai-adoption-review-board
pip install -e ".[dev]"
uvicorn vaarb.api:app --port 8031      # open http://127.0.0.1:8031
pytest -q
python -m vaarb.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model explanations.

## Technical details

- **Input.** A JSON list of requests: `name`, `purchase_decided`, `catalog_alternatives_reviewed`, `sso_scim`, `data_class` (internal or customer), `dpa_signed`, `no_training_on_our_data`, `ai_capability`, `ai_risk_assessed`, `catalog_owner`, `integrations`, `go_live_requested`, `arb_approved`.
- **Rules** (`engine.py`): `ARB-CAT-001` purchase decided with fewer than three catalog alternatives reviewed, `ARB-IAM-001` no SSO and SCIM, `ARB-DATA-001` customer data without a DPA or no-training commitment, `ARB-AI-001` AI capability without an AI risk assessment, `ARB-GO-001` go-live without board approval, `ARB-OWN-001` go-live without a catalog owner. Priority is severity times 10, plus the number of integrations for go-live findings.
- **Gate.** A request touching four or more integrations cannot be approved by one person; the full board votes. The fix for an unapproved go-live is to hold it, never to mark it approved.
- **Model path.** One call per finding to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 60, visitor id forwarded. On a gateway error, an offline tier, or an ungrounded reply, the template is used.
- **Session state** is in memory (200 sessions, least recently used evicted). The audit log is a SHA-256 chain per session. Uploads are capped at 200 KB and 500 requests; the UI renders text with `textContent` only.
- **Eval** (`evaluate.py`, report in `eval-report.md`): three lists (main, clean, hold-out with exact limits); per-rule precision, recall and F1; fix re-verification. Floors: F1 0.95, fixes 100 percent. The tests also break a rule on purpose to prove the eval fails.
- **Limits.** Requests are summarised as flags, not parsed from contracts or questionnaires. Fixes are simulated changes to the list.
- **Stack.** Python 3.11, FastAPI, a single static page. One container, `$PORT`, `GET /health`, 192 MB.
