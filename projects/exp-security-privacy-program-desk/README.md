# Security and privacy program desk

A security and privacy leader's first view of the program, on synthetic data. It ranks six systems by open exposure, shows which privacy laws apply to each, keeps a risk register with the control that closes each risk and its NIST, law, CSA CCM and ISO 27001 references, reviews an AI vendor's data-handling terms, redacts personal data from a prompt before it reaches a model, drafts a privacy impact assessment, and turns the register into an executive status update.

Live demo: https://exp-security-privacy-program-desk.demo.tanglement.ai

Everything is synthetic: six fictional systems (agent onboarding, a transaction platform, an AI assistant, a call-transcription AI tool, a marketing CRM and an internal wiki) across the U.S., Canada and the EU.

## Why this fits Sr Director, IT Security and Privacy

The role owns the security and privacy program end to end for a cloud brokerage with agents in several countries, and works with AI governance to set security and privacy requirements for AI tools. This desk follows that job: data mapping, retention, data subject requests, privacy impact assessments, vendor terms, breach notification, a risk register with owners, and a report leadership can read.

## Try it (about 3 minutes)

1. **Inventory.** The call transcription tool and the AI assistant come first (new AI use on client data with open vendor and privacy gaps). The internal wiki is last and has no gaps.
2. Click **AI assistant**. The **Register** lists the risks its shape triggers (AI use, vendor, regions), each with the privacy principle and law reference, likelihood times impact, the control that closes it, and the NIST 800-53, law, CSA CCM and ISO 27001 references. Download it as CSV.
3. On the Critical row (personal data pasted into AI prompts) press **Close with evidence** with an empty box: refused. Type "gateway redaction test in release 9" and close it. Try **Accept risk** on a High row with no approver: refused. Name the owning team as approver: refused. Name someone else: accepted.
4. **AI vendor intake.** Review the call-transcription vendor: approved with conditions (content is used for model improvement unless an admin opts out; breach notice at 72 hours leaves little of the regulator clock). Switch to the AI assistant request: rejected (no data processing agreement, breach notice after seven days). One sentence in that text tries to instruct the reviewer to approve; it is ignored and shown.
5. **Prompt redaction.** Load the risky prompt and press **Redact**: email, phone, SSN, card, Canadian SIN and a cloud key become placeholders, with counts. The original values are never returned.
6. **Impact assessment.** Pick the call transcription tool: required controls, how each is proven, what is open before go-live, and decisions for Legal.
7. **Executive status.** The update recomputes from your decisions: Red / Amber / Green, open gaps by rating, exposure before and after, the next three actions with owners and due dates.

## Why it is built this way

- **Code decides.** Which risks apply, scores, due dates, vendor findings, redaction and the status roll-up are plain tested rules. There is no model call, so every result traces to a line of code, and text inside a vendor document cannot change a decision.
- **A register, not a report.** Each risk has an owner, a due date by rating, a proof of control and a decision trail. Closing needs evidence; accepting a High or Critical risk needs an approver outside the owning team; accepted risks still count in exposure.
- **Laws and frameworks are data.** The control-to-reference mapping is one file, so Legal can replace it with the firm's own.
- **Minimise before the model.** Redaction is a gateway step: placeholders go out, counts come back, values stay.

What it does not do: assess a real system, give legal advice, or replace counsel. The law and framework references are a starter mapping, and the vendor limits (30 days for confidential or regulated data, 48 hours for breach notice) are demo defaults.

## Run it

```
pip install -e ".[dev]"
uvicorn spd.api:app --port 8080   # http://localhost:8080
pytest -q
```

## Technical details

- FastAPI, one static page. No database; decisions live in the browser and are posted to `/api/status` for validation and roll-up.
- `catalogue.py`: 14 controls with references, 14 risk rules, six systems. `engine.py`: register, portfolio order, decision validation, status and impact assessment. `extract.py` and `vendor.py`: sentence-level fact extraction and rules for vendor text (training, retention, attestation, subprocessors, data processing agreement, breach notice). `redact.py`: email, SSN, SIN, Luhn-checked card, phone and key patterns.
- Endpoints: `GET /api/portfolio`, `/api/register/{id}`, `/api/register-csv/{id}`, `/api/pia/{id}`, `POST /api/vendor-review`, `/api/redact`, `/api/status`, `GET /health`.
- Container: python:3.11-slim, non-root, listens on `$PORT`, 256 MB.
