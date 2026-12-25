# Legal plan enrollment portal

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://legal-plan-enrollment-portal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232a?logo=react&logoColor=61DAFB)](https://react.dev/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

Some employers offer a legal plan as a benefit. Staff pick a plan, the premium comes out of pay, and later they open
a legal matter that several outside systems have to handle. This app shows those steps, including what happens when
one of those systems fails.

**Live demo: [legal-plan-enrollment-portal-demo.tanglement.dev](https://legal-plan-enrollment-portal-demo.tanglement.dev)**

Members, employers, plans and attorneys are invented. The outside systems are stand-ins.

![A plan election accepted during an open enrollment window](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legal-plan-enrollment-portal/docs/main.webp)

## Try it

The data is shared by all visitors, so press **Restore sample data** first.

1. On **Enrollment**, keep Priya Raman and the Gold plan and press **Submit election**. It is accepted with a payroll entry. Pick Lena Brooks and submit again. It is refused because that employer's window has closed.
2. On **Matter intake**, choose **Outage (all retries fail)** and press **Submit matter**. The trace shows the failed calls. Press **Retry from the failed step**. The matter is scheduled.
3. On **Integrations**, press **Send employer-feed webhook** twice. The first is processed and the second is a duplicate.
4. On **Coverage assistant**, press **Ask the coverage assistant**. You see the answer, where it came from and the plan facts.

## Screens

| Screen | What it does |
|---|---|
| Enrollment | Takes a plan election and shows each employer's window |
| Members & eligibility | Checks whether a member can use a kind of legal help today |
| Matter intake | Opens a matter and shows its calls to outside systems |
| Integrations | Sends the signed employer feed and lists calls |
| Coverage assistant | Answers a question about what a plan covers |
| Standards | Shows build and runtime checks, some of them fixed text |

## How the AI is kept honest

- **Plain code decides eligibility, not the model.** A model words the assistant's answer and takes no part in elections or matters. That wording can still be wrong.
- **Some made-up figures are caught.** The check looks for forms such as 80%, $21.50 and 30 days. Other forms can pass, as can a right figure used for the wrong thing.
- **The plan changes after payroll says yes.** If the payroll call fails after its retries, the member keeps the old plan.
- **A retry skips finished steps.** A matter marked as failed resumes after the steps that finished.

![A matter that failed at one outside system](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legal-plan-enrollment-portal/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[React page] --> A[Django REST API]
  A --> D[(PostgreSQL)]
  A -->|HTTP, retries| C[Connector service]
  C --> S[Stand-ins: payroll, HR feed, attorneys, documents, billing, notices]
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

- **Model:** set `LLM_GATEWAY_URL` to the base address of a gateway that needs no key or model name. The code adds `/v1/chat/completions`. Without it the rules answer is shown.
- **Webhook:** signed with HMAC-SHA256, and an event id header that was already processed is ignored until the data is restored. The default signing secret is in the code, so set `LEGALPLAN_WEBHOOK_SECRET` outside a demo.
- **Retries:** payroll and attorney calls are tried up to three times.
- **Not included:** no sign-in, so anyone can change or reset the data. No real payroll or attorney systems. A plan's prior approval flag is not enforced when a matter is opened.
- **More:** [standards](docs/STANDARDS.md) and [why two services share a container](docs/adr/0001-two-services-one-container.md).
