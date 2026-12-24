# Pharmacy follow-up desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pharmacy-claim-reject-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A pharmacy has patients overdue for refills and prescriptions that the insurer rejected.
This app proposes the next step for each, drafts the message, and records a pharmacist's approval.

**Live demo: [pharmacy-claim-reject-desk.demo.tanglement.ai](https://pharmacy-claim-reject-desk.demo.tanglement.ai)**

The pharmacies, patients, plans and IDs are invented. The insurer is simulated, and no message is really sent.

![An overdue refill with its proposed step and draft message](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pharmacy-claim-reject-desk/docs/main.webp)

## Try it

1. The page opens on patient RF-3001. Press **Work this item** to see the proposed step, the draft and the share of days covered.
2. Press **Try an unsafe message** to see why it is blocked. Press **Restore draft**, then **Approve**.
3. Pick RF-3002 and press **Work this item**. A note mentions cost, so it proposes a pharmacist call, not a text.
4. Pick RX-1041 and press **Work this item**. Type a reason of ten characters or more and press **Approve**. The simulated insurer pays.
5. Pick RX-1047 and press **Work this item**. A note mentions hives, so the claim goes to the prescriber instead of an override.

## What it does

| Part | What it does |
|---|---|
| Pharmacy | Switches between two sample pharmacies |
| Overdue refills | Lists patients who have run out |
| Rejected claims | Lists prescriptions the insurer refused, with the reject code |
| Proposed next step | Shows the step chosen and the facts behind it |
| Audit log | Records the proposal, the approval and the result |
| Regression checks | Shows tests of the rules and the message checker |
| Reset sample data | Puts the current pharmacy's samples back |

## How the AI is kept honest

- **Code picks the next step, not the model.** Fixed rules read the claim facts and counter notes. The limit: notes are read by keyword patterns, so other wording is missed.
- **Messages are checked before approval.** The checker looks for numbers not in the draft's facts or the step's evidence, listed medicine names and some advice or promise phrases. The limit: add the reference number and "your request was approved" passes.
- **A noted allergy locks the interaction override.** The lock depends on words such as hives or allergy. The limit: "rash" is not one of them.
- **An override needs a written reason.** It needs at least ten characters, not counting spaces at the ends. The limit: the text is not judged, and there is no sign-in.
- **An actioned claim is not approved twice.** The status changes only if the claim is still open. The limit: **Reset sample data** reopens it.

![A made-up unsafe message being blocked with reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pharmacy-claim-reject-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> D[Django views]
  D --> R[Claim rules]
  D --> W[Message draft]
  W -.optional.-> M[Model gateway]
  W --> C[Message checker]
  D --> P[Simulated insurer]
  D --> Q[(Database)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, Django, gunicorn |
| Database | A local file by default, or another through `DATABASE_URL` |
| Page | React and TypeScript, built with Vite |
| Model | Optional, through a gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer and Node.

```bash
cd projects/pharmacy-claim-reject-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m rxdesk.evals
cd web && npm install && npm run build
cd ..
python -m rxdesk.boot
gunicorn rxdesk.wsgi --bind=127.0.0.1:8080
```

Open port 8080. The `Dockerfile` builds the page and the server into one image.

## Technical details

- **Rules:** overdue refills and reject codes 07, 65, 70, 75, 76, 79 and 88. An early refill is due again at 75% of the days supply, rounded up to whole days.
- **Without a model:** a built-in template writes the message, also when a model draft fails the check. Some malformed replies end in a server error.
- **Sample pharmacy:** the page names it in a request header. Anyone can change that header, so this is not access control.
- **Model data:** with a gateway set, **Work this item** sends the draft facts and a visitor address. Notes to prescribers, insurers or the file include patient and medicine names.
- **Checker gaps:** numbers written as words and medicines outside its list are not caught.
- **Not included:** sign-in, real claim transmission, protected health data handling or a clinical interaction database.
