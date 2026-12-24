# Copilot Site Access Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://copilot-site-access-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Microsoft 365 Copilot answers from every file a person can already open, so old sharing mistakes come out as answers. A security team has several ways to close a site, and the wrong one leaves a way in or locks out the team. This app works out which one fits each site, rehearses the change, and writes the script with its undo.

**Live demo: [copilot-site-access-planner-demo.tanglement.dev](https://copilot-site-access-planner-demo.tanglement.dev)**

The office, its people and its files are invented.

![Six sites with the wrong people Copilot would answer, and the routes compared for one site](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/copilot-site-access-planner/docs/screenshot.png)

## Try it

1. On **Sites**, look at **What each route does here** for *Bill cost estimates*. On the row **Remove wide access at site level**, press **Choose**. Copilot still answers nine wrong people through a folder with its own permissions, and three team members are locked out.
2. Under **Ask the site owner**, press *Keep Rosa Lind*. Then press **Use the advice on every site**. The verdict turns to *Ready on day 10*.
3. Press **Go to the rehearsal**, then **Rehearse on the newer export**. Someone shared a new folder overnight, so *Bill cost estimates* fails its check and is rolled back. The link is not deleted, because a link cannot be restored.
4. Press **Plan again on the newer export**, then **Rehearse**. All sites pass, and **Download the change script** opens up.
5. Back on **Sites**, set **Licenses go on in (days)** to 3 and press **Use the advice on every site**. Three sites get a stopgap. *Contract evaluations* cannot be closed before day 5, and the page says to move the date.

## Screens

| Screen | What it does |
|---|---|
| Sites | Verdict for the wave, the site list, and for one site the routes, ways in and questions for the owner |
| Rehearse and hand over | Runs the plan step by step on a copy, then offers the PowerShell script, the change record and the tests to run |
| Your own export | Paste, edit or load six small tables, as the plan's basis or as the newer export |
| Rules and assumptions | How each control works, how the advice is chosen, and the days it needs |

## Why it is built this way

- **It compares results, not settings.** The app tries the 64 combinations of six controls on a copy of the site. It counts who Copilot answers, who can still open the files, and who loses their work.
- **It looks past today's files.** Labeling closes the files somebody found. The app also tests the next file saved in the same folder, so a label alone does not pass on a site that holds sensitive work.
- **People go in before access goes out.** The team gets its own access first, and the rehearsal checks for lockouts after every step.
- **On each site, sharing links are deleted last, because that cannot be undone.** The final checks are worked out before the first one goes. If they would fail, the links stay.
- **An old plan does not get a script.** The download stays locked until the plan passes on the newest export. Sites outside the plan are checked too. Gaps in the plan itself are listed above the rehearsal.

![A rehearsal stopped by a folder shared overnight](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/copilot-site-access-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  E[Export: people, groups, sites, files, access, activity] --> P[Row checks]
  P --> R[Who can reach what, and how]
  R --> A[Advice: 64 combinations tried]
  A --> H[Rehearsal on a copy, with rollback]
  N[Newer export] --> H
  H --> S[PowerShell script and change record]
  F[FastAPI] -->|page only| B[Browser runs all of the above]
```

## Stack

| Layer | Choice |
|---|---|
| Planning and page | TypeScript, React 18, Vite, in the browser |
| Server | Python 3.11 and FastAPI, serves the page and `/health` |
| Output | PowerShell for PnP.PowerShell, the SharePoint Online module and Purview DLP |
| Tests | Vitest and pytest |

## Run it

Needs Docker.

```bash
docker build -t copilot-site-access-planner .
docker run -p 8080:8080 copilot-site-access-planner
```

Tests of the planning rules:

```bash
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** a loaded export stays in the browser tab. The page's security policy blocks sending it.
- **Script:** each step has its own undo. A failed step undoes the ones before it. `-Rollback` undoes the change, but a deleted link stays dead and its users get direct access instead. `-WhatIf` changes nothing. Names from an export are quoted, so they do not run as code.
- **Script tests:** they run it in PowerShell 7 against stand-ins for the Microsoft commands, and are skipped without PowerShell. The script has not been run against a real tenant.
- **Export format:** the six tables are this app's own. Map Microsoft's reports to them first. A file listed only with its link gets a copy of the permissions above it. No language model is used.
- **Assumptions:** sign-off and waiting days can be changed. The Microsoft behaviour is listed on the rules page.
- **Limits:** 1,000 people, 500 files, 60 sites, and at most 100,000 people times files. Not covered: encryption rights on labels, private and shared channels, agents, mail, and sites that already carry a restriction.
