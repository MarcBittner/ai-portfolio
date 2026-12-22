# solo-pro-booking-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://solo-pro-booking-desk-demo.tanglement.dev

![today's appointments with a charge button on each](docs/screenshot.png)

A mobile dog groomer works alone or with one helper and runs the business from a phone: who is next, who has paid, who texted. This demo puts booking, card payments and client messages on one screen, where each job takes one tap. It holds a risky card payment for a look, offers a cash advance from the groomer's own sales, and never books two visits on top of each other. The business, people and pets are invented and no real money moves.

## Try it

1. On **Today**, set **Pay with** to **New card, different ZIP** and press **Charge $95** for Juno. The payment is held. Set **Card that failed 3 times today** and charge Tank: it is blocked and nothing is taken.
2. On **Money**, press **Release**, then **Resend webhook**. The message says it was delivered twice and the ledger is unchanged.
3. Still on **Money**, set **What if I had more disputes** to **5 more** and the offer goes away. Set it back to **0 more** and press **Take the advance**. Charge another visit on **Today** and part of it repays the advance.
4. On **Book**, set **Repeat** to **Every 2 weeks** and press the first open time. Four visits are booked with a groomer and a van or table each, and you can download them for your calendar.
5. On **Messages**, press **Move booking and send** under Dana. The visit moves and the reply is sent. Type a question in the box under any client and press **Receive** to see how it is read. On **Automate**, check who would get a reminder and press **Send**.

## Why it is built this way

- **The database refuses double bookings.** PostgreSQL exclusion constraints cover each groomer and each van or table, so two people tapping the same time cannot both win.
- **Money is recorded once.** One charge per appointment, webhooks checked by signature and remembered by event id, and a ledger in whole cents where every payment's lines add to zero.
- **Every score shows its reasons.** Card risk and the advance offer are plain rules, so the groomer can see why a payment was held or an offer withdrawn.
- **The assistant suggests and the person sends.** Code reads the message and picks only times that are really open. A language model may reword the draft, and a rewrite that changes a time or price is thrown away.

## Technical details

- Python 3.11, FastAPI, PostgreSQL 15 through psycopg with parameterised SQL. React 18 and TypeScript, built with Vite, laid out for a phone first.
- Open screens update through server-sent events when a message or booking changes.
- The card processor is simulated: it signs events the way Stripe signs webhooks (`t=...,v1=` HMAC), with a published demo key.
- One Docker image with its own PostgreSQL, or `DATABASE_URL`. Visitors share one business, the sample day is rebuilt each new day, and **Start over** restores it.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the built-in wording is used.
- Tests: pytest against a real PostgreSQL covers double taps, replayed and unsigned webhooks, hold, release, refund, block, advance repayment, repeat booking with a clash, rescheduling and one-time sends. Vitest covers formatting.
- Not included: sign-in, real Stripe, real text messages, two-way calendar sync, lending compliance checks.

```sh
docker build -t solo-pro-booking-desk . && docker run -p 8080:8080 solo-pro-booking-desk
```
