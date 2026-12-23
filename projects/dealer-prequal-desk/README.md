# dealer-prequal-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://dealer-prequal-desk-demo.tanglement.dev

![dealer funding desk screen](docs/screenshot.png)

A dealer selling a boat, RV or powersports unit needs a financing answer while the buyer is still in the shop, and the deal must never be entered or paid twice. This desk answers with offers from every lending program that fits, tracks the documents, and funds the dealer once. The dealers, buyers, brands and lending rules are invented.

## Try it

1. Press **Reset sample data**.
2. Leave the form as filled in and press **Send it 10 times at once**. The message reads *Applications created: 1*, and three programs answer with a monthly payment or the reason they declined.
3. Press **Choose this offer** under *Northwake Marine Credit*, then **Mark received** on each of the five documents.
4. Press **Fund 10 times at once**. The message reads *Payments made: 1*.
5. Change **Credit score** to 640 and press **Get offers**. Each program says why not, and one names the down payment that would get a yes.

## Why it is built this way

- Each application carries a request key that is unique in the database, so a double click or a retry on a bad connection returns the first application instead of making another.
- Funding locks the deal's row and the funding table allows one row per deal. Either one alone stops a second payment.
- Program rules are plain functions with no database, so every limit and the counteroffer are tested directly.
- The server enforces the document rule. A greyed-out button is only a convenience.

## Technical details

- Python 3.11, Django 5 JSON API on gunicorn, PostgreSQL 15.
- React 18 and TypeScript, built with Vite and served by Django.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Sample data is shared by all visitors.
- Tests run in CI: pytest against a real PostgreSQL, including parallel submit and parallel funding and a fixed query count for the queue, and Vitest for the screen helpers.
- Not included: sign-in, a credit bureau pull, document uploads, payments.

```sh
docker build -t dealer-prequal-desk . && docker run -p 8080:8080 dealer-prequal-desk
```
