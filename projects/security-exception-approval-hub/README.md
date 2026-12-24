# Security exception approval hub

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://security-exception-approval-hub-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Vite 5](https://img.shields.io/badge/Vite-5-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

A security team gets requests by chat and email: let this old tool stay, give me access, I lost my
phone. Later nobody can say who approved what. This hub puts them in one list, sends each to the
right approver, and keeps the history.

**Live demo: [security-exception-approval-hub-demo.tanglement.dev](https://security-exception-approval-hub-demo.tanglement.dev)**

The people, requests and systems are invented.

![The request list as a security analyst sees it, with approve and reject buttons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-exception-approval-hub/docs/main.webp)

## Try it

1. Press **Reset demo data**. As the engineer in **Signed in as**, press **Fill an example**, then **Submit request**. A high risk request appears, waiting for the analyst.
2. Switch **Signed in as** to the security analyst and press **Approve** on it. It now waits for the CISO. Switch to the CISO and press **Approve** again.
3. As the analyst, open **Flow runs** and tick **Ticketing system is down**. As the engineer, open **Requests** and submit the example again. It says it needs attention.
4. As the analyst, open **Flow runs**, untick the box and press **Resubmit**. The ticket is created, without the reason text.
5. Switch to the finance lead and open **Dashboard**. The numbers cover finance requests only. Under **Requests**, open one: the reason is hidden.

## Screens

| Screen | What it does |
|---|---|
| Requests | The form, the list you may see, and the approve and reject buttons |
| Flow runs | The latest runs step by step, alerts for failed ones, and the latest messages to the ticketing system |
| Dashboard | Open, late and expiring requests, time to decide, and requests by week |
| Permissions | What each group may do with each list |

## Why it is built this way

- **The server decides who sees what.** A department lead gets the requests of that department, without the reason text, and other requests are left out of the answer. There is no real sign-in: a visitor picks a person from a menu, so this shows the rules and does not protect data.
- **A high risk request needs two approvals.** Restricted data, more than 30 days, or a serious incident makes it high risk. If the analyst is late and has not answered after a reminder, the request is escalated, and then the CISO alone can approve it.
- **An approver cannot decide on their own request.** The server refuses it, whatever the page shows. It compares the chosen person, so without real sign-in a visitor can switch and approve.
- **Sensitive reasons stay inside.** The ticketing system gets the reason text only when the data is marked internal. The type of request and the system name are still sent.
- **A failed step is shown and can be run again.** The ticket is tied to the request, so a rerun does not make a second one. The demo fails before the ticket is made. It does not try a ticket that was made but whose reply was lost.

![A failed run and its rerun, which created the ticket](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/security-exception-approval-hub/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|chosen person| A[Node server]
  A --> R[Role rules]
  R --> L[Request list]
  L --> F[Flow steps]
  F -->|reason only if internal| T[Stand-in ticketing system]
  F -->|failure| X[Alert and resubmit]
  F --> P[Analyst, then CISO]
```

## Stack

| Layer | Choice |
|---|---|
| Screen | TypeScript, React 18, Vite 5 |
| Server | Node 22 `http` module, no runtime packages |
| Data | In memory: requests, runs, alerts and tickets |
| Tests | Vitest |

## Run it

Needs Node 22. No database and no key. The page opens on port 8080.

```bash
npm ci
npm test
npm run build
npm start
```

## Technical details

- **Privacy:** visitors share one list, and what you type is visible to them. A restart or **Reset demo data** clears it.
- **Stand-ins:** the list, the flow and the report stand in for SharePoint, Power Automate and Power BI. No such account is connected. The formula beside each number shows how a report would write it.
- **Clock:** **Move 24 hours forward** triggers reminders and escalation. Anyone may press it.
- **Limits:** the list holds 200 requests. An approval shows its end date, and nothing is switched off when it passes.
- **Tests:** 9 tests cover the approval steps, escalation, roles, the reason text, reruns and refused calls.
- **Not included:** real sign-in, a database, email, and files to import into a real account.
