# Deal desk for a cloud services practice

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloud-practice-deal-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before a cloud services team sends a proposal, its leader needs to know whether the design meets the team's standards and who has the hours to deliver it. This app reviews the design, staffs it with solution architects and drafts the opening of the proposal.

**Live demo: [cloud-practice-deal-desk-demo.tanglement.dev](https://cloud-practice-deal-desk-demo.tanglement.dev)**

Clients, people and prices are invented.

![The deal desk with one opportunity open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-practice-deal-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. Six opportunities appear. **Northwind Freight** is open with three **blocker** findings, and **Send proposal** is greyed out.
2. Press **Use reference architecture**. The Terraform is replaced by a standard design, and the review reads **Passes all 11 reference architecture standards.**
3. Under **Staffing**, choose **Priya Raman** for Hybrid cloud, **Elena Petrova** for Infrastructure-as-Code and **Hannah Okafor** for Security. The **Proposal** box reads **Ready to send.**
4. Press **Draft proposal summary**. A short text appears with its source under it. Then press **Send proposal**. The stage becomes **Proposal sent**.
5. Look at **Hiring gaps** at the bottom. Harbor Mutual needs Hybrid cloud and VMware hours that nobody has free.

## What it does

| Part | What it does |
|---|---|
| **Open pipeline** | Heads a strip of totals: pipeline value, weighted value, win rate and how booked the team is. |
| **Opportunities** | Lists client, offering, stage, price, design blockers and, for deals in Discovery or Scoping, roles staffed. A client name opens it. |
| **Design review** | Lists the findings for the saved design and what to change. **Review design** saves the text in the box. |
| **Staffing** | Picks an architect for each role of the offering. |
| **Proposal** | Says what is missing, drafts the summary and sends. |
| **Solution architect capacity** | Shows booked hours for six architects, and **Hiring gaps**. |

## How the AI is kept honest

- **The design review is plain rules, not a model.** It lists 11 standards in [review.py](src/dealdesk/review.py): 7 blockers and 4 warnings. The limit: the rules match text patterns, so an open port written as a separate ingress rule resource is not caught.
- **A model draft is checked before it is shown.** The check looks for the client name, the duration and the price as text, and rejects a percent sign or words such as guarantee, certified or savings. A rejected draft gives way to a fixed template. The limit: the match is loose. A draft saying 18 weeks passes where 8 is meant, as does a promise to halve costs.
- **The screen says where the summary came from.** It shows a model label or "Practice template (no model)", with a short note. The limit: the app does not verify which model answered.
- **The server holds back a proposal with an open blocker or an empty role.** The send request is refused, apart from the greyed button. The limit: warnings do not stop it, and you can send without drafting a summary.
- **An assignment beyond an architect's free hours is refused.** A new choice that does not fit is greyed out in the list. The limit: hours are one weekly total, with no start or end dates.

![A reviewed and staffed proposal with its summary](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-practice-deal-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> P[Practice data in memory]
  P --> R[Design review rules]
  R --> H[Design block reader]
  A --> S[Summary check and template]
  S -. optional .-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Page | One HTML file with its own script |
| State | In memory |
| Model | Optional, through a model gateway you point it at |
| Packaging | Dockerfile |
| Tests | pytest |

## Run it

Needs Python 3.11+.

```bash
cd projects/cloud-practice-deal-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m dealdesk
```

Then open http://localhost:8080. Set `PORT` to use another port.

## Technical details

**Privacy.** The app has no sign-in. State is shared by visitors and resets when the app restarts, so do not paste a private design. When `LLM_GATEWAY_URL` is set, drafting a summary sends the gateway the client name, need, offering, duration, price, architect names and the address the request came from. The Terraform is not part of that request.

**Limits.**

- A design can be up to 20,000 characters.
- The block reader is not a full Terraform parser. The review does not run a plan against a cloud account and does not replace a policy scanner.
- The encryption and availability zone rules do not look at storage buckets or database clusters.
- Changing an architect after drafting keeps the old summary text.

**Data.** Four offerings, six architects and six opportunities are written in [practice.py](src/dealdesk/practice.py). Reference designs: [terraform.py](src/dealdesk/terraform.py).

**Tests.** pytest checks that the reference designs pass, that sample faults are caught, that sending an unready proposal is refused, that an overbooking is refused and that a draft with a savings promise is replaced.

**Not included.** Rules for other clouds, email and a sales system link.
