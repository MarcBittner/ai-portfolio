# Backend security desk: threats, design review and risk status

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://backend-security-architecture-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security architect for a digital asset backend has to show where the risks are and what to
do before a new design is built. This desk lists threats for each service, reviews three
design briefs and reports a risk status.

**Live demo: [backend-security-architecture-desk-demo.tanglement.ai](https://backend-security-architecture-desk-demo.tanglement.ai)**

The wallet platform, its services and its data are invented.

![The services of an invented wallet platform ranked by exposure](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/backend-security-architecture-desk/docs/main.webp)

## Try it

1. On **1. Architecture**, click the Withdrawal API row. Its register opens with 14 threats.
2. Click the first row of the register, a Critical one, and press **Close with evidence** with the box empty. It is refused. Type "policy tests in release 9" and press it again.
3. Click a High row, type a reason of at least 10 characters and press **Accept risk** with no approver. It is refused, and so is "Payments Platform". "Head of Risk" is accepted.
4. Open **3. Design review** and press **Review design**. The first brief reads HOLD. Pick the second brief and press it again: SHIP WITH CONDITIONS.
5. Open **4. Risk status** and press **Update risk status**. It reads Red.

## What it does

| Part | What it does |
|---|---|
| Architecture | Shows trust zones and data flows and ranks services by exposure before any decisions |
| Threat model and register | Rates each triggered threat, names a control and a proof, and exports CSV |
| Design review | Runs rules over a design brief and gives a verdict, with a question for each finding |
| Risk status | Sums open, closed and accepted risks and names the next actions |
| Reviewer note | Asks a model, or a rules template, for a short note |

## Why it is built this way

- **Rules build the register and the verdict.** Most threats are triggered by declared facts about a service, and a few apply to all. Limit: the facts are written by hand, and no real system is read.
- **A design is held on a critical finding or on three high ones.** Other findings give SHIP WITH CONDITIONS. Limit: a fact set to "n/a" is skipped, so a brief marked "n/a" throughout reads SHIP.
- **A decision needs a written note.** Accepting a High or Critical risk also needs an approver name that is not the owning team's exact name, ignoring case and outer spaces. Limit: the name and the evidence are typed text that nothing verifies.
- **Accepted risks stay in the exposure score.** Limit: in Risk status they leave the open count, so accepting the five Critical risks turns Red into Amber.
- **A model figure of two or more ordinary digits is checked.** If its digits are not among the facts, the rules note is shown. Limit: single digits and words are not checked, and a sign, comma or leading point is ignored.

![A design brief held with its findings and questions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/backend-security-architecture-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  C[Invented services and controls] --> A
  A --> R[Threat rules and register]
  A --> D[Design rules]
  A --> M[Model gateway over HTTP]
  M --> N[Number check]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or newer, FastAPI, pydantic |
| Page | One static HTML file |
| AI | A chat completions service whose base address is `LLM_GATEWAY_URL` |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer. The model is optional.

```bash
cd projects/backend-security-architecture-desk
bash run.sh setup
bash run.sh test
bash run.sh serve
```

Then open http://127.0.0.1:8078.

## Technical details

- **Catalogue:** 6 services and 5 trust zones, 18 threats and 19 controls, with NIST 800-53, CIS v8, CSA CCM and ISO 27001 references.
- **Rating:** likelihood times impact. A Critical gap is due in 30 days, High in 60, Medium in 90 and Low in 180.
- **Design review:** 16 rules over the facts of a brief. The page offers three briefs; other facts go through `POST /api/design`.
- **Data:** decisions are kept in the browser session and sent to the server to compute the status. There is no database.
- **Model:** with a gateway set and the box ticked, it is sent a short summary of the service or design and a visitor id.
- **Tests:** they cover the design rules, verdict levels, decision rules, the status sum, the number check and the API.
- **Not included:** no cloud scan and no audit result. The control references are a starting map.
