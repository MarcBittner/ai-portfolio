# Mailbox Breach Scope Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://mailbox-breach-scope-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A phishing mail gives a stranger one mailbox at a healthcare provider. The IT manager must now say whose health data was in
reach, who has to be told, and by when. This desk reads the Microsoft 365 audit log, separates the intruder from the user,
counts the people, and works out each deadline.

**Live demo: [mailbox-breach-scope-desk-demo.tanglement.dev](https://mailbox-breach-scope-desk-demo.tanglement.dev)**

The mailbox, the people, the health plans and the log are invented.

![The deadlines and the sessions of one mailbox](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mailbox-breach-scope-desk/docs/screenshot.png)

## Try it

1. Read **Who must be told**. A health plan comes first, 24 hours after discovery. 431 people are proven.
2. Under **Which sessions were the intruder's?**, untick `192.0.2.155`. It used the user's laptop session from another address. The proven count falls to 220. Tick it again.
3. Under **What could they reach?**, compare the two locked files. One counts, because the message with its password was opened too. The other is marked **Locked, left out**: the list names no message with its password.
4. Under **What the log cannot show**, press **Count them**. Your own patients go from 366 to 590, past 500, so the large HHS report, the media and the Attorney General join the list.
5. Under **The record**, press **Copy record** or save the list of the 693 people.

## What it does

| Part | What it does |
|---|---|
| Who must be told | Each duty with its latest date, the number of people and the rule |
| Which sessions were the intruder's? | Groups the log by session and address, and suggests which are not the user |
| What could they reach? | Each message, the people it names and the log entry that counts it in or out |
| What the log cannot show | The people who are neither proven nor ruled out, for you to count or argue |
| The record | The decision in writing, held back while a question is open |
| Use your own export | Reads your audit log, mail list and contract hours in the browser |

## Why it is built this way

- **A stolen session is told apart by its address.** The desk groups by session and address together, so a copied session shows up beside the laptop it was taken from. You set the tick.
- **Each log record proves only what it can.** A `Bind` record proves the messages it names. A `Sync` record proves the folder and leaves the rest of the mailbox in doubt, as Microsoft advises. When `IsThrottled` is true, opened mail can go unrecorded for 24 hours, so that mail is not ruled out. A throttled record of the user counts too. So does a log with a gap at either end.
- **A lock is as good as the place of its password.** A locked file leaves the count only when the message with its password was out of reach.
- **The limits differ by one person.** HHS is told at 500 people or more, the media and the Attorney General above 500. People held for a health plan are counted for that plan, not toward your own 500.
- **A changed fact reopens the decision.** When a tick changes who is in doubt, your earlier answer no longer counts, and the record waits.

![The doubtful mail counted, and the record it leads to](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mailbox-breach-scope-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  A[Purview audit export] --> L[log.ts reads records]
  M[Mail list with people] --> L
  L --> S[scope.ts: sessions, reach, people, duties]
  T[Your ticks and answers] --> C[caseFile.ts: open questions and record]
  S --> C --> P[Page]
  F[FastAPI] -->|built files, no outgoing requests allowed| P
```

## Stack

| Layer | Choice |
|---|---|
| Rules and page | TypeScript, React 19, Vite |
| Server | Python 3.11 with FastAPI and Uvicorn, for the built files only |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Docker, then open http://localhost:8080. The tests need Node 22 and Python 3.11.

```bash
docker build -t mailbox-breach-scope-desk .
docker run -p 8080:8080 mailbox-breach-scope-desk
```

The tests:

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

## Technical details

- **Privacy:** files are read in the browser and kept in memory until the tab closes. `connect-src 'none'` makes the browser refuse requests to other places.
- **Rules used:** 45 CFR 164.402 to 164.410 and California Civil Code 1798.82 with the 30-day limit in force since January 2026. Contract hours come from you.
- **Mail list:** the audit log names messages, not patients. You need a list from a content search that says who is in which message.
- **Limits:** one mailbox at a time. What the intruder did in SharePoint or OneDrive is listed, not judged. Rules made in Outlook are not read, so their mail stays in doubt. Weak or reused passwords on locked files are for you to judge. Patients are taken to live in California. Clinic licensing rules, other states and delays asked for by the police are not covered. Moved mail is judged by the folder in the list. Counsel has the last word.
- **Tests:** the counts, the dates and the 500 limits were worked out by hand.
