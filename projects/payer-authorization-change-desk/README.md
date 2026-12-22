# payer-authorization-change-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://payer-authorization-change-desk-demo.tanglement.dev

![visits at risk screen](docs/screenshot.png)

A physician group needs to know, before a patient arrives, whether the health plan has approved the visit. This screen lists the upcoming visits that have no usable prior authorization and says why. It then shows two changes that must not break that list: the payer sends a new file format, and the database changes while people are using it. All patients and data are invented.

## Try it

1. Press **Reset sample data**. **Visits at risk** reads 25 of 40, each with a reason in the **State** column. Click a patient's initials: the record opens and the **Activity log** records it.
2. Press **Load with old reader**. All 6 rows of the payer's new file are held back and no visit changes.
3. Press **Load with new adapter**. 1 authorization is added, 3 are updated and the count drops to 21. Two rows stay held back, one with an unknown decision code and one for a member who is not on the roster.
4. Press **1. Expand**, then **3. Drop old column**. The drop is refused because rows are not yet copied.
5. Press **2. Backfill a batch** three times, then **3. Drop old column**. It now succeeds. The fingerprint of the response other systems read is the same at every step.

## Why it is built this way

- Both payer layouts are translated into one internal shape. A new format means a new adapter, and nothing downstream changes.
- A row that cannot be trusted is held with its reason. Guessing at a decision code could send a patient to an unapproved visit.
- The schema changes in three Alembic steps: add, copy in batches, then drop. Each step compares the old API response before and after, and rolls back if it differs.
- While both sets of columns exist, every write goes to both, so a payer file can arrive in the middle of a migration.

## Technical details

- Python 3.11, FastAPI (`/docs`), SQLAlchemy 2 with parameterised SQL, Alembic, PostgreSQL 15.
- React 18 and TypeScript, built with Vite.
- `GET /api/v1/authorizations` is the contract for existing readers, validated by a Pydantic model that rejects extra fields.
- Patient names are shown as initials until a record is opened.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: pytest against a real PostgreSQL covers every blocker reason, repeat loading of the same file, and a payer file arriving at each migration phase.
- The dates are fixed around 1 March 2027 so the sample stays the same on any day.
- Not included: sign-in, user roles, real payer formats such as X12 278 or FHIR.

```sh
docker build -t payer-authorization-change-desk . && docker run -p 8080:8080 payer-authorization-change-desk
```
