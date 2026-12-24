# Compliance Lockout Forecast

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://compliance-lockout-forecast-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

For the engineer who runs Intune and Conditional Access. A company decides that only
compliant devices may open its mail and files. On the morning the policy goes live, people
are locked out, and the cause is hard to find. This app runs the last sign-ins again as if
the policy were on. It names who loses access, traces each case back
to the setting behind it, and shows what a repair would change.

**Live demo: [compliance-lockout-forecast-demo.tanglement.dev](https://compliance-lockout-forecast-demo.tanglement.dev)**

The people, devices and policies are invented.

![The forecast for Monday, with the people locked out and the biggest cause](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/compliance-lockout-forecast/docs/screenshot.png)

## Try it

1. Read the first screen: 54 people locked out on Monday 15 March. The biggest cause is two Intune profiles that disagree. Under **Who to call**, press **Why?** beside Finance 01 to follow it back to an exclusion that Intune does not support.
2. Press **See what to repair**, then **Apply** on *Exclude "Encryption ring - PCs"*. The count drops to 35. Six of those 25 people stay out, because their PC does not sync or runs an old Windows.
3. Press **Apply** on the app protection repair, then on the emergency account. The count is 29.
4. Under **Buy time with grace**, press **14 days** for Windows compliance. Monday falls to 11, but the chart climbs back to 29 on 23 March. Set **Locked-out people the help desk can take** to 11 and the answer becomes *Ready for Mon 15 Mar, but only until Tue 23 Mar*.
5. Under **The change, as Graph requests**, read the requests in order. **Take it back** shows the ones that undo them.

## What it does

- **What locks them out, and what repairs it:** each cause with its head count, and repairs with their price.
- **People locked out, if it were on that day:** the count for three weeks, so a lockout that grace only delays is visible.
- **Who to call:** each affected person, and the chain behind each refused sign-in.
- **The change, as Graph requests:** the plan as requests to review. The page sends none.
- **Use your own tenant:** edit one list, or paste the Graph answer for it. The page names the lists that are still the sample's.

## Why it is built this way

- **Exclusions are read the way Intune supports them.** An exclusion counts only when it is the same kind of group, user or device, as the assignment it narrows. A mixed one is named as a cause, because it looks right in the portal.
- **Repairs are tried before they are offered.** The number on each button comes from running the whole forecast on a changed copy. It is as good as the assumptions listed at the foot of the page.
- **Grace is shown as a delay.** It is counted from the day the compliance policy was created, or from enrolment when that is later. If the later lockout is more than the help desk can take, the answer is not a plain yes.
- **The export stays in the browser.** The calculation runs there, and the server sends a Content-Security-Policy with `connect-src 'none'`, so the browser refuses background requests from the page's scripts. The rule does not cover following a link or a browser extension.

![After four repairs: 11 people locked out on Monday, and 29 again from 23 March when grace ends](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/compliance-lockout-forecast/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[FastAPI] -->|static files| B[Browser]
  S[Sample or pasted Graph lists] --> R[Sign-in replay in TypeScript]
  B --> R
  R --> A[Assignments and conflicts]
  R --> C[Device compliance by day]
  R --> D[Advice, repairs and Graph requests]
```

## Stack

| Layer | Choice |
|---|---|
| Page and rules | TypeScript, React 19, Vite |
| Server | Python 3.11, FastAPI, Uvicorn |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Node 22 and Python 3.11.

```bash
cd web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn lockout.main:app --port 8080
```

Then open [localhost:8080](http://localhost:8080).

## Technical details

- **Privacy:** nothing is stored. The day, the help desk number and the chosen repairs are kept in the address, so a reload keeps them. A pasted list is lost on reload.
- **Rules read:** BitLocker or disk encryption, minimum OS version, jailbreak, check-in limit, grace, app protection, hybrid join, and users, groups, apps, platforms and client types in Conditional Access. Other checks are listed on the page as not judged.
- **Assumption on profile conflicts:** when two profiles give a setting different values, neither counts as applied.
- **Limits:** one Conditional Access policy at a time, and 50,000 rows a list. Nested groups have to be flattened first. A person who did not sign in during the export is not counted, and Graph's sign-in list holds interactive sign-ins only. An emergency account is recognised by its name.
- **Data:** 240 accounts written out in `web/src/sample.ts`, in groups small enough to count. The tests compare the forecast with those counts.
- **Not included:** a connection to a tenant, and sending the changes.
