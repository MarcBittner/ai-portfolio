# license-renewal-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://license-renewal-desk.demo.tanglement.ai

![renewal queue with one licensee charged twice](docs/screenshot.png)

A health agency that still handles license renewals on paper has staff retyping forms, looking licenses up by hand and keying fees into a finance system. This demo moves that work into a web application: the form is validated, the license is checked with the licensing board, and the fee is charged once even when the finance system fails to reply. All people, licenses and fees are invented, and both outside systems are stand-ins.

## Try it

1. Press **Reset sample data**, then **Check license** on **Dana Whitfield**. The status changes to **Checked**. The same button on **Marcus Ibarra** sends the renewal back: 18 continuing education hours, 24 required.
2. Set **Finance system** to **Saves the charge, reply is lost** and **Payment handler** to **Before the fix**. Press **Approve and charge** on Dana. Under **Charges in the finance system** you see two charges for one renewal.
3. Press **Reset sample data**, check Dana again, choose the same finance setting with **After the fix**, and approve. There is one charge, and **Calls to outside systems** shows the retry answered "already charged, nothing added".
4. Press **Fill from a sample paper form**, then **Submit renewal**. The email field is marked. Change **Email** to `jordan.okafor@example.org` and submit again. Jordan Okafor joins the queue.
5. Under **Slow queue investigation** press **Measure old query**, then **Measure new query**. The table shows the SQL statement count and time for each.

## Why it is built this way

- Each charge carries an idempotency key made from the renewal number. A retry after a lost reply cannot create a second charge, because the finance side refuses a repeated key.
- A renewal is claimed in the database before finance is called, so a double click starts one charge. If finance never answers, the renewal stays **Checked** and the reply is HTTP 424, not a false approval.
- The queue reads every renewal and its latest history note in one SQL statement with a lateral join and an index. The old row by row version is kept only so the difference can be measured.
- Every field is labelled, errors are tied to their field, results are announced to screen readers, and tables scroll on a phone. This is good practice, not a Section 508 audit.

## Technical details

- Node 22, TypeScript, Express 5 REST API with Zod validation. React 18 built with Vite.
- PostgreSQL with parameterised SQL through `pg`. The image starts its own server, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- The licensing board and finance system are separate HTTP routes under `/sim`, called with `fetch`, a timeout and up to three attempts.
- API: `GET/POST /api/renewals`, `POST /api/renewals/:id/check`, `POST /api/renewals/:id/approve`, `GET /api/reconciliation`, `POST /api/speed`, `POST /api/reset`, `GET /health`.
- Tests: Vitest with Supertest against the real database engine: form errors, both payment handlers, finance down, double approval, and that old and new queries return the same rows.
- Not included: sign-in and roles, real payment or board connections, stored files, database migrations.

```sh
docker build -t license-renewal-desk . && docker run -p 8080:8080 license-renewal-desk
```
