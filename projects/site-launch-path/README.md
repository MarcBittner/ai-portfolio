# site-launch-path

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://site-launch-path-demo.tanglement.dev

![sites with forecast launch dates, and one site's plan](docs/screenshot.png)

Opening a drone delivery site takes a lease, a survey, a design, several permits, construction, factory equipment and test flights, each owned by a different team. This screen answers when each site will really go live, which task is holding that date and who owns it. The sites, teams and dates are invented.

## Try it

1. Press **Reset sample data**. It reads **1 of 4 sites will miss their target date. 1 blocked.**
2. Click **PHX-01 Mesa rooftop dock**. It is **3 days late**, and the chain that sets its date starts at the zoning permit.
3. Under **Update from an outside system**, keep **About** = *Zoning permit*, **Says** = *delayed* and **Days from today** = *41*. Press **Send update**: the site is now **24 days late**. Press **Send the same update again**: it is marked **duplicate** and nothing moves.
4. Set **Says** to *approved* and press **Send update**. The site is now **5 days early**, and the factory equipment sets the date instead of the permit.
5. On the card **Pour the pad and run power**, press **Complete**: it is refused with **Waiting on: Building permit**. Press **Override**, type a reason in **Reason for override** and press **Mark done**. The reason appears under **History**.

## Why it is built this way

- The launch date is calculated from the task dependencies and never typed in, so it cannot disagree with the plan.
- Every outside update carries an ID and a sequence number. A repeat or an older message changes nothing, so a sender can safely retry.
- An approval that arrives before its predecessor is finished is held for a person and not applied.
- A blocked plan can still be overridden, but only with a written reason. History entries are hash-chained, so editing one is detected.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), PostgreSQL 15 through psycopg with parameterised SQL.
- React 18 and TypeScript, built with Vite.
- Writes lock the site row, so two updates to one site are applied in turn.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. Data resets on restart, and visitors share it.
- Tests: pytest against a real PostgreSQL for the forecast, repeat and old updates, held approvals, overrides and history edits. Vitest for the screen logic.
- Not included: connections to a real permit or ERP system (the screen sends the updates), sign-in, a message queue, maps, documents, schema migrations. The hash chain does not stop someone who can rewrite the whole table.

```sh
docker build -t site-launch-path . && docker run -p 8080:8080 site-launch-path
```
