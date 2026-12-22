# medical-records-request-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://medical-records-request-desk-demo.tanglement.dev

![request queue beside an open request with a failed authorization check and three possible charts](docs/screenshot.png)

A records team gets requests for patients' medical records from patients, law firms, health plans and clinics. Each one must go to the right chart, under valid permission, with nothing the requester may not see, before its due date. This desk checks each of those and will not release a package until they pass. All patients, organisations and records are invented.

## Try it

1. Press **Reset sample data**, then **Maria Alvarez** in the request queue. **Authorization in date** shows **Fail** and **Release records** (further down) is greyed out.
2. Press **Read the letter with AI**. It lists the record types and dates the letter asks for, names the model that read it, and says whether that agrees with the scope on file.
3. Leave the three boxes unticked and press **Log a new signed authorization**. All checks under **Permission to disclose** pass.
4. Under **Which chart is this patient?** press **Confirm this chart** on **NH-20418**. Records from both sources appear. The psychotherapy note, the addiction programme note, the old emergency visit and the record types not asked for are marked **Withheld**, each with its reason.
5. Press **Release records**. The line reads "Released 4 records, 17 pages, to Ridge and Pratt LLP. 5 withheld." and the audit trail records it.

## Why it is built this way

- Checks, withheld reasons and days left are computed from the records on every read, not stored, so the screen cannot disagree with the data.
- The server refuses a blocked release and returns the same package if release is pressed twice. The greyed button is only a convenience.
- The model only proposes a scope. Code drops any record type, date or special category that is not in the letter, and the scope on file is not changed. With no model, keyword rules read the letter and the screen says so.
- A retried intake with the same `Idempotency-Key` returns the first request, and the queue pages by due date and id, so a long history does not slow later pages.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), PostgreSQL 15 through psycopg with parameterised SQL. 20,000 closed requests are seeded behind the four open ones.
- Next.js 15, React 19 and TypeScript, exported as static files and served by the API.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: pytest against a real PostgreSQL (release blocking, withheld categories, intake retries, paging, the check on model output). CI also type-checks and builds the web app.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint.
- The release rules are a simplified illustration, not legal advice. Not included: sign-in, real record systems, sending files.

```sh
docker build -t medical-records-request-desk . && docker run -p 8080:8080 medical-records-request-desk
```
