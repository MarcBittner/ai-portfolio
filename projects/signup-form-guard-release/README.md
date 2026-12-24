# Signup form guard release

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://signup-form-guard-release-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)](https://www.php.net/)
[![Vue](https://img.shields.io/badge/Vue-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

For the engineering manager of a team that runs signup forms for many customers. Bots type strangers' addresses into the forms, and the confirmation emails bring complaints that hurt delivery for everyone. A guard that is too strict turns away real subscribers. This tool replays last week's signups and picks the guards that the team can build this week.

**Live demo: [signup-form-guard-release-demo.tanglement.dev](https://signup-form-guard-release-demo.tanglement.dev)**

All customers, signups and addresses are invented, and no real email is sent.

![The advice for four engineer days, with the limits and the first two guards](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/signup-form-guard-release/docs/screenshot.png)

## Try it

1. Under "Which customers pay for it", press **Design conference**. Its visitors shared one venue network, so the network limit turned them away.
2. Press **Go live**. Monday's signups are new to the advice. The stop rule sees that people on a campus network do confirm, and lets that network through.
3. Press **Send their emails and kill the worker halfway**. The worker process dies in the middle. After a few seconds a new one finishes the job, and no email goes out twice.
4. At the top, press **Use that many days**. One more day buys a kinder guard, and fewer real people are turned away. Press **Go live again** to compare.
5. Press **Reset sample data** to start again.

## What it does

| Part | What it does |
|---|---|
| Advice | Picks guards and settings that fit the free days, and says what more days would buy |
| The five guards | Shows what each guard does alone, and lets you test your own setting |
| Which customers pay for it | Counts real people turned away for each form, and lists the signups |
| Monday | Sends new signups through the guards on a real queue, with a stop rule |
| Use your own signups | Replays a pasted table or a CSV file |

## Why it is built this way

- **The answer to the confirmation email tells people from bots.** Someone who pressed the link is real. A bounce or a complaint is bad. No answer proves nothing, so the tool does not count it as either. This means that the true number of people turned away is higher than the number shown.
- **Limits come first, then people.** The advice looks at all 480 sets of guards that the settings allow. It keeps those within your days and your limits for complaints and bounces. Among them it takes the one that turns away the fewest real people. If none fits, it says so.
- **One guard looks across customers.** An attack on one person's inbox puts one address into many forms. Each form sees a single normal signup, so only a count over all forms finds it.
- **A guard can be wrong on a new day.** The stop rule lets one network through on one form when at least half of its first signups have confirmed. It needs three answers to judge, which is thin evidence, so the exception stays that small.
- **A second try is safe.** Each email has a key that is saved before it leaves. The mail service here is a stand-in that takes each key once. A real service must offer the same.

![Monday after the worker died: all held emails sent, none twice, and the bot networks still held](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/signup-form-guard-release/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  V[Vue page] -->|limits, days, own rows| L[Laravel]
  L --> W[(PostgreSQL: what each guard saw)]
  W --> R[Replay of every set of guards]
  R -->|advice and reasons| V
  V -->|start Monday| Q[(Jobs table)]
  Q --> K[Worker]
  K -->|decisions, stop rule| W
  K -->|key and email| M[Stand-in mail service]
```

## Stack

| Layer | Choice |
|---|---|
| Server and worker | PHP, Laravel with its database queue |
| Database | PostgreSQL 17 |
| Screen | Vue, TypeScript, Vite |
| Tests | PHPUnit and Vitest |

## Run it

Needs Docker, or PHP 8.3, Composer, Node 22 and a PostgreSQL database for the tests.

```bash
docker build -t signup-form-guard-release .
docker run -p 8080:8080 signup-form-guard-release
```

Server tests: run `composer install`, set `DATABASE_URL` to an empty PostgreSQL database, then run `vendor/bin/phpunit`. Tests of the page:

```bash
cd web
npm ci
npm test
```

## Technical details

- **Counting:** window functions in SQL count signups from one network in 10 minutes, one address in an hour, and a form's last hour against its usual hour. Attempts count even when a guard stops them.
- **Usual hour** is the median of the hours that had a signup, and at least 3.
- **A check** costs the share of people who leave there. You set that share. Bots are assumed to fail it.
- **The Monday run** saves decisions, exceptions and progress in one transaction for each quarter of an hour, so a new worker goes on where the last one stopped.
- **Own data:** networks and addresses are replaced by numbers in the browser. The server replays the rows in a temporary table and drops it. At most 5,000 signups.
- **Privacy:** a run of Monday is deleted after two hours, when the next run starts. A restart starts with a fresh database.
- **Not included:** sign-in, a real mail service, a real form, and a guard that learns.
