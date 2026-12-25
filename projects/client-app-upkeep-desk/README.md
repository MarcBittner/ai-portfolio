# Client application upkeep desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://client-app-upkeep-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)
![Symfony 7](https://img.shields.io/badge/Symfony-7-000000?logo=symfony&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

A firm runs a few applications for itself and its clients, looked after by a part-time
contractor. This desk takes each fault or change from design to live support, asks for proof
at each step, keeps a change log and counts the contracted hours.

**Live demo: [client-app-upkeep-desk-demo.tanglement.dev](https://client-app-upkeep-desk-demo.tanglement.dev)**

The applications, clients and figures are invented.

![The board with requests in each stage and the hours used this week](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-app-upkeep-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. The board shows five requests, one in each stage, and 8.5 of 25 contractor hours used.
2. On "Large uploads are lost without a message", enter 14 in **Tests passed** and 1 in **Tests failed**, then press **Move to Deploy**. It is refused. Change the failures to 0 and press it again. The card moves to Deploy.
3. On "Monthly invoice skips entries from the last day", press **Release** with **Documentation line** empty. It is refused. Type a line about the fix and press **Release**. The card moves to "Live and supported".
4. Press "Time and billing" at the top of the board. Your line is first under **What changed**. Press **Back to the board**.
5. On "Export the scorecard as a PDF for clients", enter 20 in **Hours** and press **Log hours**. It is refused, because only 16.5 of the 25 hours are left.

The demo is shared, so another visitor can reset or change it while you look.

## What it does

| Part | What it does |
|---|---|
| Board | Requests in Design, Build, Test, Deploy, and Live and supported |
| Hours | Logs contractor hours on a request against the weekly 25 |
| Report a fault or request a change | Adds a request in Design |
| Documentation | A page for each of the three applications, with its change log |

## Why it is built this way

- **A request moves one stage at a time.** The server asks for an acceptance check, a branch name, test counts with no failures, then a documentation line. The limit: these are typed in, and nothing checks them against Git or a test run.
- **A release writes the change log.** The line goes into the application's log in the same transaction as the move to live. The limit: a short line that says nothing is accepted, and two releases for one application at the same moment could lose a line.
- **The documentation line has at most 140 characters.** A longer one is refused, so the log stays short to read. The limit: length is the only thing that keeps it readable.
- **The weekly limit is checked under a database lock.** Entries saved at once take turns, so they are added up one by one. The limit: no date is stored with them, so used hours carry over into a new week.

![A release refused for want of a documentation line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-app-upkeep-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Twig page with jQuery] --> C[Symfony controller]
  C --> S[Desk service]
  S --> W[Stage rules]
  S --> D[(PostgreSQL)]
  C --> B
  C --> R[Sample data reset]
  R --> D
```

## Stack

| Layer | Choice |
|---|---|
| Page | Twig templates and jQuery |
| Server | PHP, Symfony 7 |
| Data | Doctrine ORM on PostgreSQL |
| Tests | PHPUnit |

## Run it

Needs PHP 8.3 with the `pdo_pgsql` and XML extensions, Composer and an empty PostgreSQL database. Put
its address in `DATABASE_URL`, then open port 8080.

```bash
cd projects/client-app-upkeep-desk
sh -c "composer install"
export DATABASE_URL="postgresql://user:password@localhost:5432/desk?serverVersion=16"
export PORT=8080
sh start.sh
```

`start.sh` drops and rebuilds the desk's tables before it serves. The PHPUnit tests rebuild
them too, so use a throwaway database.

## Technical details

- **Rules:** the proof each stage asks for is in `src/Entity/WorkItem.php`. A change answers with the redrawn board.
- **Hours:** logged in quarter hours.
- **Requests:** a description is 8 to 80 characters.
- **Privacy:** there is no sign-in, and visitors share the data.
- **Docker:** the image starts its own PostgreSQL, or uses `DATABASE_URL` when set.
- **Tests:** PHPUnit drives the HTTP endpoints against a real PostgreSQL.
- **Not included:** database migrations, links to Git or deployment systems, and weekly reset of hours.
