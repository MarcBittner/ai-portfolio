# Legal plan matter portal

[![Live demo: none](https://img.shields.io/badge/live_demo-none-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/legal-plan-matter-portal)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232a?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A member of a legal plan asks for help with a will or a contract. The desk has to check they are covered, then book an
attorney, prepare documents, record the fee and send a notice. This app shows that chain, including what happens when
an outside system fails.

**Live demo: [none right now, source code](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/legal-plan-matter-portal)**

Members, employers, plans and attorneys are invented. The outside systems are stand-ins.

![A matter with its calls to outside systems](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legal-plan-matter-portal/docs/main.webp)

## Try it

Start it as under Run it. Press **Restore sample data** if you have used it before.

1. On **Members & eligibility**, keep Dana and press **Verify eligibility**: eligible. Pick Priya Raman and verify again.
2. On **Matter intake**, keep the defaults and press **Submit matter**. The trace shows a failed provider call, a second try and then the matter is scheduled.
3. Choose **Outage (all retries fail)** and press **Submit matter**. Then press **Retry from the failed step**. The matter is scheduled.
4. On **Integrations**, press **Send employer-feed webhook** twice. The first is processed and the second is a duplicate. Priya is now eligible on the first tab.
5. On **Coverage assistant**, press **Ask the coverage assistant**. Without a model you see the answer from the plan rules.

## Screens

| Screen | What it does |
|---|---|
| Members & eligibility | Checks whether a member can use a kind of legal help today |
| Matter intake | Opens a matter and shows its calls to outside systems |
| Integrations | Sends the signed employer feed and lists calls |
| Coverage assistant | Answers a question about what a plan covers |
| Standards | Shows build and runtime checks, some of them fixed text |

## How the AI is kept honest

- **Plain code decides eligibility, not the model.** A model words the assistant's answer and takes no part in matters. That wording can still be wrong.
- **Some made-up figures are caught.** The check looks for forms such as 80%, $450.00 and 30 days. Other forms can pass, as can a right figure used for the wrong thing.
- **A retry skips finished steps.** A matter marked as failed resumes after the steps that finished.
- **The model is optional.** With no gateway set, the answer comes from the plan rules and the screen says so.

![A matter that failed at one outside system](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legal-plan-matter-portal/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[React page] --> A[Django REST API]
  A --> D[(PostgreSQL)]
  A -->|HTTP, retries| C[Connector service]
  C --> S[Stand-ins: HR feed, attorneys, documents, billing, notices]
  A -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Material UI, SASS |
| API | Django 5, Django REST Framework |
| Data | PostgreSQL for a `postgres://` or `postgresql://` `DATABASE_URL`, else SQLite |
| Outside systems | A small Python service on its own port |
| Tests | pytest, Vitest, ruff |

## Run it

Needs Python 3.11 or later and Node with npm. This uses SQLite.

```bash
pip install -e '.[dev]'
cd web
npm ci
npm run build
cd ..
python services/connector/app.py &
python src/manage.py migrate
python src/manage.py seed_demo
python src/manage.py runserver 8080
```

Then open port 8080.

## Technical details

- **Model:** set `LLM_GATEWAY_URL` to the base address of a gateway that needs no key or model name. The code adds `/v1/chat/completions`.
- **Webhook:** signed with HMAC-SHA256, and an event id header that was already processed is ignored until the data is restored. The default signing secret is in the code, so set `LEGALPLAN_WEBHOOK_SECRET` outside a demo.
- **Retries:** each submit or retry tries the attorney call up to three times.
- **Fees:** the billing stand-in splits the gross fee by the coverage percentage.
- **Not included:** no sign-in, so anyone who can reach it can change or reset the data. No real attorney or billing systems. A plan's prior approval flag is not enforced when a matter is opened.
- **More:** [standards](docs/STANDARDS.md) and [why two services share a container](docs/adr/0001-two-services-one-container.md).
