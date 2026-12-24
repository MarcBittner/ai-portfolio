# Cut Line and Release Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cut-line-release-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)
![Symfony](https://img.shields.io/badge/Symfony-000000?logo=symfony&logoColor=white)
![Vue](https://img.shields.io/badge/Vue-4FC08D?logo=vuedotjs&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

An engineering manager has to say what ships this month, whether a risky change may go out, and
why work is slow. This app shows the three on one page. It draws a cut line through the work
list, runs checks before a release, and shows where a change waits.

**Live demo: [cut-line-release-desk-demo.tanglement.dev](https://cut-line-release-desk-demo.tanglement.dev)**

The team, the work items and the change records are invented.

![The work list with its red cut line and the written risk statement](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cut-line-release-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. Set **Incident action days** to 20 and press **Recalculate**. The team has 48 days instead of 62. The cut line moves up, and **CDN: purge cache by tag** no longer ships.
2. Type a name in **Accepted by** and press **Record acceptance**. Then press the up arrow next to **CDN: purge cache by tag**. The page says that the plan changed after it was accepted and asks you to get it accepted again.
3. In section 2, press **Run checks on this version**. Two of the four checks fail, because the proposed firewall rule lets a stranger in. Press **Go**. The page shows "Go refused" and the reasons.
4. Press **Send back and take the correction**, then **Run checks on this version**. The four checks pass. Fill in **Rollback step** and **On call for this release** and press **Go**. The decision is logged with both answers.
5. In section 3, look at **Median hours per stage**. A change waits 36 hours for review, against 8 hours for writing it.

## What it does

| Part of the page | What it does |
|---|---|
| What we ship this month | Work in priority order, a cut line, and a written statement of risks to accept |
| Release go / no-go | Shows a change, runs four checks on it and records the decision |
| Where a change waits | Median hours per stage, AI-assisted against hand-written changes, planned against delivered |
| Delivery numbers | Deploys, lead time, failure rate and time to restore, each with its DORA band |

## Why it is built this way

- **There is one cut line.** Once an item does not fit, the items below it are not committed, even a small one that would fit. That keeps the order meaningful, and it can leave days unused. In step 1 it leaves 12 of 48 days free.
- **An acceptance belongs to the exact text.** The app stores a fingerprint of the written statement, so a changed plan has to be accepted again. The statement holds only the total of other work. Moving a day from incidents to toil leaves the text, and so the acceptance, as it was.
- **The checks run the code that is on the screen.** The wrong rule is kept on purpose. A new version needs its own check run. There are four fixed cases, so a pass means that these four work and no more.
- **The server decides on a go, not the button.** It refuses while a check fails or while the rollback step or the on-call name is empty. It cannot judge what you type, so one letter counts as an answer.
- **Delivery numbers come from change records.** The app counts them from 39 invented changes over 90 days. The AI split is a comparison of two small groups. It does not show what caused a difference.

![A proposed firewall rule whose go is refused, with the three reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cut-line-release-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  V[Vue page] -->|JSON| A[App.php routes]
  A --> P[Plan: cut line and statement]
  A --> R[Release: checks and go rule]
  R --> W[Two versions of the allowlist rule]
  A --> D[Delivery: medians and bands]
  A --> DB[(PostgreSQL)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Vue, Vite 6 |
| Service | PHP, Symfony HttpFoundation and Routing |
| Data | PostgreSQL through PDO |
| Tests | PHPUnit, with the API tests on a real PostgreSQL |

## Run it

Needs Docker. The image carries its own PostgreSQL. Set `DATABASE_URL` to use another server.

```bash
cd projects/cut-line-release-desk
docker build -t cut-line-release-desk .
docker run -p 8080:8080 cut-line-release-desk
```

Then open port 8080 on your machine. For the tests you need PHP 8.3, Composer and an empty PostgreSQL database. Set `DATABASE_URL`, run `composer install` and start PHPUnit from the `vendor` folder.

## Technical details

- **Data:** eight work items and one release, written again at each start and by the reset button. Visitors to the live demo share it.
- **Limits:** the corrected firewall rule reads IPv4 addresses only. Toil and incident days must be whole numbers from 0 to 100.
- **Bands:** the limits for Elite, High, Medium and Low are fixed in `Delivery.php`.
- **Tests:** the six tests cover the cut line, the stale acceptance, the firewall rule, the go rule and the delivery numbers. Without `DATABASE_URL` the API tests are skipped.
- **Not included:** sign-in, a second team, and a live connection to a repository or a deploy pipeline.
