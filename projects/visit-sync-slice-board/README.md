# visit-sync-slice-board

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://visit-sync-slice-board-demo.tanglement.dev

![visit scheduling sync board](docs/screenshot.png)

Research sites book study visits in their own calendars, and the study team's record drifts from them. This board is for the engineering manager who ships that sync in small pieces. Each piece says what "done" means and what result counts as success, then is checked against the sites' bookings after release. The sites, participants and discovery notes are invented.

## Try it

1. Press **Reset sample data**, then pick **2. Moves and cancellations follow**. 35% of listed visits show the wrong day.
2. Tick **The pilot site coordinator has seen it on their own visits** and press **Release to pilot site**. The pilot measures 10% against a target of 2% or less.
3. Press **Roll out to all sites**. It is refused: **The pilot misses its target.**
4. Press **Change: order by site version number**, then **Roll out to all sites**. The wrong-day count at the top drops to 0. Visits outside their allowed days now show up with no warning, which is what slice 3 is for.
5. Pick **4. Write bookings back into the site calendar**, type a reason in **Why, in one line** and press **Stop**. Open **Update for leadership** to read the result in plain words.

## Why it is built this way

- The success target locks at release, so the bar cannot move after the result is in.
- Results are computed from the site's messages, repeats and late arrivals included. Nobody types a status.
- Changes apply in the site's version order. Arrival order let a retried old message undo a newer move.
- Some work ends in discovery. The write-back idea can be stopped with a reason before anyone builds it.

## Technical details

- TypeScript throughout: React 18 front end, Node 22 HTTP API, PostgreSQL through parameterised SQL.
- Site messages, slices and the decision log are stored in PostgreSQL. The study record is rebuilt from the messages on each read.
- The rules live in `src/rules.ts` and the API enforces them. A refused action returns 409 with a reason.
- One Docker image with its own PostgreSQL, or set `DATABASE_URL`. Data resets on restart, and visitors share it.
- Tests cover repeated messages, message order, the release gates and discovery, most of them through the API against a real PostgreSQL.
- Not included: sign-in, a message broker such as Kafka, a real calendar connection, more than one study.

```sh
docker build -t visit-sync-slice-board . && docker run -p 127.0.0.1:8080:8080 visit-sync-slice-board
```
