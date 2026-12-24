# consent-path-attacker

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://consent-path-attacker-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A release test for teams whose service asks a parent before a child may chat. A normal call,
made in the wrong order or by the wrong person, can open chat that no parent agreed to.
This tool looks for that order, shows the calls, and tests the fix.

**Live demo: [consent-path-attacker-demo.tanglement.dev](https://consent-path-attacker-demo.tanglement.dev)**

The service, the games and the children are invented.

![The page after an attack on release 2.7: a card says open chat is on for Child B and the only yes was for Child A](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/consent-path-attacker/docs/screenshot.png)

## Try it

1. Press **Attack release 2.7**. After a few seconds a card says "Open chat is on for Child B. The only yes was for Child A." Under it are the calls that did it. Press **Run it again, step by step** to send them live. The event list of Child B shows no yes.
2. When the run is done, open the card "One code for Child A was accepted 2 times." Press **Check the code twice**. After about half a minute the page says "This fix does not hold." Press **Lock the row**. The page says "This fix held in this budget."
3. Under "Plant a hole yourself", tick a hole and press **Attack**. The attacker is not told which one. The result shows how long it took.
4. Press **Attack release 2.6**. After about a minute the result says "Nothing found in this budget". The list "Not covered" comes first.

The **3-minute tour** button walks these steps.

## What it does

| Button | What you get |
|---|---|
| **Attack release 2.7** | Broken rules, with the calls and a Go test |
| **Plant a hole yourself** | Holes you choose, and whether they were found |
| **Show the plan** | For a pasted OpenAPI file: which call feeds which |

One search runs at a time. A second visitor waits and sees their place in the line.

![Two fixes for the one-time code: the first does not hold, the second held](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/consent-path-attacker/docs/detail.png)

## Why it is built this way

- **The judge is not the attacker.** After a sequence, the rules are checked against the service's own event list and a fresh read by the customer's server. A finding is cut until no call can be left out, and must break again three times. The limit: a service that writes a false event list fools the judge.
- **The search follows the data.** It reads from the OpenAPI file which answer gives a value to which later call, and builds calls from values it has seen. The limit: it stops at six calls and at the end of its time.
- **A fix is tested, not believed.** The fixes are written by hand. The run sends the old proof again, repeats the search, and checks that a parent can still say yes. The limit: a fix holds for what was searched in that time.
- **Races are counted.** Two calls are sent at the same moment up to 200 times. The service has no sleep to help. Between reading and changing a record it writes an audit row. That widens the window, so a rate here says nothing about the rate in your service.

## Architecture

```mermaid
flowchart LR
  page[Next.js page] --> site[Go web server]
  site -->|starts for one run| cpa[Attacker: cpa]
  site -->|starts for one run| svc[Invented service: gatekeep]
  cpa -->|HTTP calls| svc
  svc --> db[(PostgreSQL, one schema per run)]
```

The service has eight holes that a flag file turns on. The attacker does not get that file.

## Stack

| Layer | Choice |
|---|---|
| Service, attacker, command, web server | Go |
| Data of the service | PostgreSQL |
| Page | Next.js and TypeScript, exported to static files |

## Run it

The demo, in one container:

```sh
docker build -t consent-path-attacker .
docker run --rm -p 8080:8080 consent-path-attacker
```

The command, against the invented service with one hole:

```sh
docker run -d --rm -p 5432:5432 -e POSTGRES_PASSWORD=postgres postgres:15
echo swapped-consent > holes.txt
DATABASE_URL=postgres://postgres:postgres@localhost:5432/postgres go run ./cmd/gatekeep -listen 127.0.0.1:9000 -flags holes.txt
```

Then, in a new terminal:

```sh
go run ./cmd/cpa run --openapi examples/gatekeep/api.yaml --rules examples/gatekeep/rules.yaml --actors examples/gatekeep/actors.yaml --target http://localhost:9000 --budget 60s
```

It reports the broken rule and fails. For your own service, the test copy needs a call that lists what happened to a session, and a test inbox if a parent gets a code by mail. A public address is refused unless that server allows the test. See [docs/IN-YOUR-PIPELINE.md](docs/IN-YOUR-PIPELINE.md), [docs/RULES.md](docs/RULES.md) and [docs/QUESTIONS.md](docs/QUESTIONS.md).

## Technical details

**What the tests cover.** Each of the eight holes, alone, is found within a fixed number of calls. The release without holes has no finding with ten times that number. The wrong fix is caught, and the right one survives 5,000 pairs. The generated Go test fails on the broken release and passes on the fixed one. Public targets and redirects are refused.

**What is not included.** It finds holes that a rule describes and that need at most six calls. With many holes at once, the slowest may be missed. It does not say that a release is secure. A model can suggest rules if `LLM_GATEWAY_URL` is set. There is no sign-in, and nothing a visitor pastes is kept.
