# Coaching Check-in Queue

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://coaching-checkin-api-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Postgres 16](https://img.shields.io/badge/Postgres-16-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

A health coach cannot read each member's log each morning, and a member who stops logging is
easy to miss. This app takes daily check-ins and device readings and gives coaches a short,
ranked list of who is slipping and why.

**Live demo: [coaching-checkin-api-demo.tanglement.dev](https://coaching-checkin-api-demo.tanglement.dev)**

All people and data are invented.

![Coach queue with one member open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coaching-checkin-api/docs/main.webp)

## Try it

1. Press **Reset sample data**. **Coach queue** lists about 50 of the 200 members, highest score first, with the reasons for each.
2. Click the top member to see their last days. Press **Draft a message**, edit it if you like, then press **Approve and send**. The member leaves the queue. Nothing is really sent.
3. Open **Member check-in**, press **Send check-in**, then **Send the same request again**. The second answer says nothing was written twice.
4. Open **Device data import** and press **Import readings**. Three sample rows are rejected, each with a line number and a reason, and the rest load. Press it again: nothing new loads.
5. Open **Query speed** and press **Compare both**. You see 601 database queries against 1, both timings, whether the results match, and PostgreSQL's query plan.

## Screens

| Screen | What it does |
|---|---|
| Coach queue | Ranked members with reasons, a filter by coach, a member's recent days and a message box |
| Member check-in | Sends sleep, steps, mood and a note, and shows the request and the answer |
| Device data import | Loads a CSV of glucose, heart rate and weight readings |
| Query speed | Runs the queue two ways on the same data and compares them |

## How the AI is kept honest

- **A model draft has to pass a code check.** It must use the member's first name, be 20 to 600 bytes, and contain no digits, brackets or words such as insulin, medication or diagnosis. The limit: the word list is short, so advice in other words passes, and so do numbers written as words.
- **The template stands in when the model fails.** If no gateway is set, it is busy, it does not answer, or the draft fails the check, you get a fixed message and the page says why. The limit: the template only speaks about the first reason on the list.
- **The queue is one query.** It reads the tables once for all members. Asking about one member at a time is kept as a comparison, and a test checks that both give the same list. The limit: that test needs a database and is skipped without one.
- **A retried check-in is not stored twice.** The page sends a key with each check-in, and a repeat with the same key and values writes nothing. The limit: the key is optional in the API, and without it a repeat overwrites that day's row.
- **A file sent twice adds nothing.** Rows are staged, then merged on member, kind and time. The limit: a corrected value for the same three is skipped, not updated.

![Device import with rejected rows and their reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coaching-checkin-api/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|JSON and CSV| G[Go HTTP server]
  G -->|pgx| D[(PostgreSQL)]
  G -.optional.-> M[Chat-completions gateway]
  M -.draft.-> C[Draft check]
  C --> G
```

## Stack

| Layer | Choice |
|---|---|
| App | Go 1.22, standard library HTTP routing |
| Database | Postgres 16 through pgx |
| Page | HTML, CSS and JavaScript embedded in the binary |
| AI | A chat-completions gateway if you set one, for message drafts |
| Container | Docker, built on the Postgres image |

## Run it

Needs Go 1.22 or newer and an empty PostgreSQL database. The app drops and rebuilds its tables at each start.

```bash
cd projects/coaching-checkin-api
export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres
go test ./...
go run ./cmd/server    # then open http://localhost:8080
```

With Docker, the container starts its own PostgreSQL:

```bash
docker build -t coaching-checkin-api .
docker run -p 8080:8080 coaching-checkin-api
```

## Technical details

- **Queue rules:** no check-in for 3 days or more; glucose averaging over 140 mg/dL this week; sleep down an hour or more; steps under 70% of before. Sleep and steps compare the last 7 days with the 28 before. A member messaged in the last 2 days is left out.
- **Privacy:** visitors share one database and there is no sign-in. With a gateway, a draft request sends the first name, the goal and the reasons, with digits removed from goal and reasons. The Docker image sets a gateway by default; set `LLM_GATEWAY_URL` to empty to use the template only.
- **Messages:** the app does not send a draft by itself. A message is recorded by the button or a direct API call, and its text is not checked beyond a length of 1 to 600 bytes.
- **Import limits:** a file with more than 2000 data rows, a wrong header or broken CSV is refused as a whole. The request body is capped at 256 KB.
- **Data:** built from a fixed seed and dated from the current day.
- **Routes:** `GET /api/coach/queue`, `GET /api/members/{id}`, `POST /api/members/{id}/checkins`, `POST /api/members/{id}/draft`, `POST /api/members/{id}/messages`, `POST /api/import`, `GET /api/perf`, `POST /api/reset` and `GET /health`.
- **Not included:** per-coach permissions, schema migrations and real message delivery.
