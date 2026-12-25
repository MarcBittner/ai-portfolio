# Review Board for New Software, Vendors and AI Tools

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vendor-ai-adoption-review-board.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Teams keep asking for new apps, vendors and AI tools, and a review board has to check each
one against the same rules. This app runs those checks, lists what is missing, ranks it and
records who signed off each fix.

**Live demo: [vendor-ai-adoption-review-board.demo.tanglement.ai](https://vendor-ai-adoption-review-board.demo.tanglement.ai)**

All requests and names are invented.

![Ranked findings for a queue of six requests](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vendor-ai-adoption-review-board/docs/main.webp)

## Try it

1. Press **Analyze the sample**. Six requests load and nine findings appear, highest priority first.
2. On any card, press **Explain**. An explanation appears on the card.
3. Find the card for coding-agent-pilot. Type a name in **approver name**, press **Approve**, then **Apply (simulated)**. The finding goes, and the **Audit** tab shows two entries.
4. Press **Approve** on the go-live card for acquired-crm-integration. It is blocked, because the request touches five integrations.
5. Open the **Eval** tab to see precision and recall for each rule.

## Screens

| Screen | What it does |
|---|---|
| Findings | One card per failed rule, with priority, proposed fix and buttons to explain, approve, apply or reject |
| Data | The request list as a table |
| Audit | Each approval, rejection and applied fix, with a hash |
| Eval | Scores for each rule against hand-written answers |
| Bring your data | Paste your own list as JSON |

## How the AI is kept honest

- **Code decides what counts as a finding.** Six written rules and the priority numbers are plain functions, and the model only explains a finding afterwards. The limit: the text "false" in a yes or no field counts as yes.
- **The model's digits are checked.** If the model's answer holds a digit string that the facts do not, or runs past 600 characters, a template is shown instead. The limit: numbers written as words, and wrong claims without numbers, pass.
- **One name cannot sign off a wide go-live.** When a request touches four or more integrations, approving its go-live approval finding is refused. The limit: its other findings can still be approved, two requests with the same name get mixed up, and there is no board vote screen.
- **A fix is applied only after approval.** The app re-runs the rules on a patched copy and keeps it only if the finding clears and no new one appears. The limit: the approver name is not checked against anyone, and there is no sign-in.

![A wide go-live request blocked from single approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vendor-ai-adoption-review-board/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  I[Sample or pasted JSON] --> R[Six rules]
  R --> F[Ranked findings]
  F -->|Explain| M[Model gateway]
  M --> C[Number check or template]
  F -->|Approve| A[Apply on a copy and re-run rules]
  A --> L[Hash-chained audit list]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, uvicorn |
| Page | One static HTML file |
| Storage | In memory only |
| Model | Optional gateway set by `LLM_GATEWAY_URL` |
| Container | Dockerfile that runs as a non-root user |

## Run it

Needs Python 3.11 or newer. Run from this folder.

```bash
pip install -e ".[dev]"
uvicorn vaarb.api:app --port 8031   # http://127.0.0.1:8031
pytest -q
python -m vaarb.evaluate            # rewrites eval-report.md
```

Set `LLM_GATEWAY_URL` to get model explanations. Without it, the template is shown.

## Technical details

- **Input fields.** `name`, `purchase_decided`, `catalog_alternatives_reviewed`, `sso_scim`, `data_class`, `dpa_signed`, `no_training_on_our_data`, `ai_capability`, `ai_risk_assessed`, `catalog_owner`, `integrations`, `go_live_requested` and `arb_approved`.
- **Rules.** A purchase decided with fewer than three catalog alternatives reviewed; no single sign-on and automatic account provisioning; customer data without a data agreement or a no-training promise; an AI feature without a risk assessment; go-live without approval; go-live without an owner.
- **Ranking.** Severity times ten, plus the number of integrations for the go-live approval finding.
- **Fixes.** A fix changes values in the list. For go-live without approval it withdraws the go-live request.
- **Model call.** One request per **Explain** press, capped at 30 for each analyzed list. The gateway receives a visitor id taken from the forwarded-for header or the caller's address.
- **Sessions.** Up to 200 are kept, and the least recently used is dropped. Pressing **Analyze the sample** again starts a new session list and an empty audit. A restart loses everything.
- **Uploads.** Up to 500 requests, and a 200 KB body limit read from the declared length.
- **Eval.** Three sample lists with answer keys. It fails below an F1 of 0.95 or if a fix that can be approved does not clear its finding.
- **Names.** A pasted name with ? or # breaks that card's approve, apply and reject buttons.
- **Not included.** No reading of contracts or questionnaires, and no connection to a real app catalog.
