# coaching-checkin-api

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://coaching-checkin-api-demo.tanglement.dev

![coach queue with one member open and a drafted message](docs/screenshot.png)

A health coach with fifty members cannot read every log every morning, and the member who stops logging is the easiest one to miss. This demo takes daily check-ins and device readings from members and gives each coach a short, ranked list of who is slipping and why. All people and data are invented.

## Try it

1. Press **Reset sample data**. The **Coach queue** lists about fifty of 200 members, the most urgent first, with the reason for each.
2. Click the top member to see their last days. Press **Draft a message**, edit the text if you like, then press **Approve and send**. The member leaves the queue. Nothing is really sent.
3. Open **Member check-in** and press **Send check-in**, then **Send the same request again**. The second answer says nothing was written twice.
4. Open **Device data import** and press **Import readings**. Three rows load and three are rejected, each with its line number and reason. Press it again: nothing loads, three are already stored.
5. Open **Query speed** and press **Compare both**. You see 601 database queries against 1, both timings, a check that the results match, and PostgreSQL's query plan.

## Why it is built this way

- The queue is one query that reads each table once. Asking about one member at a time is kept only as a comparison, and a test fails if the two ever disagree.
- A check-in carries an idempotency key, because phones retry on bad networks and a retry must not count twice.
- Imports are copied into a staging table and then merged, so a device that sends the same file again adds nothing.
- A language model may draft the message and code checks it: it must use the member's name, give no medical language and quote no figures. If it fails, or the model is down, the standard template is used and the screen says so. A coach always approves.

## Technical details

- Go 1.22, standard library HTTP routing, PostgreSQL 16 through pgx. The page is plain HTML and JavaScript embedded in the binary.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. The data is rebuilt at start, and visitors share it.
- Routes: `GET /api/coach/queue`, `GET /api/members/{id}`, `POST /api/members/{id}/checkins`, `/draft` and `/messages`, `POST /api/import`, `GET /api/perf`, `GET /health`.
- Tests: queue rules, import parsing, draft checks, and an API test against a real PostgreSQL, all run in CI.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Set it to empty to use the template only.
- Not included: sign-in, per-coach permissions, schema migrations, real message delivery.

```sh
docker build -t coaching-checkin-api . && docker run -p 8080:8080 coaching-checkin-api
```
