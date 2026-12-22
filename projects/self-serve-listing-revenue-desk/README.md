# self-serve-listing-revenue-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://listing-revenue-desk-demo.tanglement.dev

![revenue by job screen](docs/screenshot.png)

A local media company sells promoted events and featured business listings to small businesses, self-serve, at a low monthly price. Its product leader needs to know why some buyers stay, why others cancel, and which changes really made money. This demo groups every subscription by the job the buyer hired it for (Clayton Christensen's jobs-to-be-done idea), shows what a holdout test can prove, and lets you buy as a customer would. All businesses, figures and quotes are invented.

## Try it

1. Open the page. In **Which jobs renew**, the row **Announce we are new or changed** shows the weakest **Month 2** and **Month 4** figures.
2. Click **Fill the room for a date**. The card below shows the four forces (push, pull, habit, anxiety), the next bet with its stop rule, and recent orders and cancellations.
3. Press **Holdout proof**. **All visitors** reads **Ship it**. Set **Segment** to **Bring people in on slow days**: it reads **Not proven yet** and no revenue is credited.
4. Press **Self-serve checkout**, keep **Fill the room for a date**, and press **Place test order**. An order number appears and **Monthly recurring revenue** rises by $29.
5. Set **What do you need done?** to **Announce we are new or changed**. **Plan** offers **$49 once**. Press **Reset sample data** to start over.

## Why it is built this way

- Revenue is grouped by job, not by product. The same listing renews for a plumber waiting for calls and gets cancelled by a bakery that only wanted to announce an opening.
- Only the gap against a holdout counts as attributed revenue, and only when the whole 95% interval is above zero. Growth on the chart alone proves nothing about a change.
- A one-time price is offered, and accepted by the server, only for a job that happens once.
- Each job carries one next bet with an owner, a measure and a stop rule, so a team can act on the table.

## Technical details

- TypeScript, Next.js 15 (App Router), React 19, Node.js 22.
- `lib/metrics.ts` holds recurring revenue, retention, churn and the holdout readout (difference in mean 90-day revenue per visitor, normal 95% interval; credited revenue is that lift times the visitors who saw the change). `lib/data.ts` generates the same sample data on every start.
- API: `GET /api/state`, `POST /api/order`, `POST /api/reset`, `GET /health`.
- State is held in memory, is shared by all visitors and resets on restart.
- Tests (Vitest) cover recurring revenue, retention of young cohorts, the holdout rule and order validation.
- Not included: payments, sign-in, a database, analytics integrations.

```sh
docker build -t self-serve-listing-revenue-desk . && docker run -p 8080:8080 self-serve-listing-revenue-desk
```
