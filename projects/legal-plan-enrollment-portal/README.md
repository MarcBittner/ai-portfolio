# legal-plan-enrollment-portal

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://legal-plan-enrollment-portal-demo.tanglement.dev

![member plan election accepted during an open enrollment window](docs/screenshot.png)

For a company that sells legal plans as an employee benefit. Members choose a plan while their employer's window is open, the premium goes to payroll, and later they open a legal matter that several outside systems must handle. The demo shows those steps, including what happens when one of those systems fails. Members, employers, plans and attorneys are invented.

## Try it
The data is shared by all visitors, so press **Restore sample data** first.

1. On **Enrollment**, keep Priya Raman and Gold and press **Submit election**: accepted, with a payroll entry. Pick Lena Brooks and submit: refused, her employer's window is closed.
2. On **Matter intake**, choose **Outage (all retries fail)** and press **Submit matter**. The trace shows three failed calls. Choose **Healthy** and press **Retry from the failed step**: the matter is scheduled.
3. On **Integrations**, press **Send employer-feed webhook** twice. The first is processed, the second is ignored as a duplicate.
4. On **Coverage assistant**, press **Ask the coverage assistant**. You see the model's sentence, the rules answer it was checked against, and the facts sent.
5. On **Standards**, read the lint, test, migration and database checks reported by the running service.

## Why it is built this way
- The plan changes only after payroll accepts the deduction, so a payroll outage leaves the old plan in place.
- Outside systems sit behind a separate connector service. Every attempt is logged with its status and timing.
- Retrying a failed matter repeats only the steps that did not succeed.
- Coverage is decided by rules in the database. A model only words the answer, and a number that is not in the plan facts rejects its wording.

## Technical details
- React 18, TypeScript, Material UI and SASS; Django 5 with Django REST Framework under `/api/v1/`; PostgreSQL; a small connector microservice. One container runs all of it.
- `DATABASE_URL` uses your own PostgreSQL. `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint; without it the rules answer is shown.
- The webhook is signed (HMAC-SHA256) and its event id is unique in the database.
- Code review checklist: [docs/STANDARDS.md](docs/STANDARDS.md).
- Tests: pytest for enrollment, eligibility, retries, the webhook and the wording guard; Vitest for the screens. The image build runs both.
- Not included: sign-in, real payroll or attorney systems.

```sh
docker build -t legal-plan-enrollment-portal . && docker run -p 8080:8080 legal-plan-enrollment-portal
```
