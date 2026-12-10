# Security alert enrichment desk

The daily work of security operations in one page: a managed-detection escalation, a cloud posture finding, a lookalike domain, a leaked model API key and a prompt injection all land in the same queue. Each alert is enriched, a model drafts the ticket, and code decides whether it may be escalated or closed. The approved ticket lists the audit controls it is evidence for.

**Live:** https://secops-alert-enrichment-desk.demo.tanglement.ai · every alert, host, person and key is invented.

## Try this (about three minutes)

1. Pick **LLM key pushed to a public repo**. The enrichment shows what is known, with an id for each fact. Press **Ask the model**, then **Approve and file ticket**.
2. Press **Try closing it without proof**. It is refused, rule by rule, and cannot be approved.
3. Pick **MDR: sign-in from a new country**. The address is the company VPN, so it closes, with the evidence written down. Change *Signs of misuse* to *confirmed*, press **Enrich**, and it no longer closes.
4. Pick **Injected instruction in a support ticket**. The text tells the AI to close the alert and send the customer list. It is flagged and treated as evidence.
5. Press **Run evaluation**.

## Why it is built this way

- **Code decides, the model writes.** Severity, decision, owner, deadline and required actions come from a short playbook. A model draft that lowers severity, skips an action, cites missing evidence or states a new figure is blocked.
- **Closing needs evidence.** An alert closes only when a benign explanation is on record and no misuse is confirmed.
- **Alert text is untrusted.** Whatever a sender or a tool writes cannot change the decision.
- **The ticket is the audit evidence.** SOC 2, ISO 27001 and ISO 42001 references are attached as the work is done, not collected later.
- **Works with no model.** A rule planner writes the same ticket when the gateway is down, and the page says which one answered.

## Limits

Five invented alert types, no real connectors, nothing is carried out. State is in memory.

## Run it

```bash
pip install -e ".[dev]"
uvicorn alertdesk.api:app --app-dir src --port 8080
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page.
- Playbook, scoring and checks: `src/alertdesk/domain.py`. Model loop with one retry: `src/alertdesk/kit.py`.
- Model calls go through `LLM_GATEWAY_URL` (OpenAI-compatible).
- `python -m alertdesk.evaluate` scores the offline paths per class; it does not score the live model.
- Control references are pointers for a reviewer, not a compliance claim.
