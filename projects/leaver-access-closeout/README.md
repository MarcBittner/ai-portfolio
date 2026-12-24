# Leaver Access Closeout

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://leaver-access-closeout-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-149ECA?logo=react&logoColor=white)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When someone leaves, IT closes the ticket. Weeks later an old login, a mail forward or a shared password may still work.
This app compares closed offboarding tickets with what the admin exports still show, puts the removal in a safe order,
and signs a leaver off only when a newer export proves it.

**Live demo: [leaver-access-closeout-demo.tanglement.dev](https://leaver-access-closeout-demo.tanglement.dev)**

The company, its people and all accounts are invented.

![A leaver with a closed ticket and six ways in still open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leaver-access-closeout/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. Three of four closed tickets are not closed. **Tessa Rourke** has six ways in open, and one was used after the last day.
2. Under **Order of work**, set **New administrator** to **Grant Oyelaran**. It is refused, because Grant leaves on 20 Nov. Choose **Noor Haddad**, then press **Carry out ready steps**. The open entries now read *Sent, not proven*.
3. Press **Take fresh exports**. The care platform took the removal but holds it: three visits are still open. Choose **Owen Pike** under **Takes over the visits**, press **Carry out ready steps**, then **Take fresh exports** again.
4. Tick **Passed to the security lead**, write a name, and press **Sign as closed**. **Download closing record** appears.
5. Open **Maria Santos**. A live account fits her name, but a current colleague has the same name. The app asks instead of guessing.

## Screens

| Screen | What it does |
|---|---|
| Leavers | Each leaver's ways in, with the export and line behind each one, the order of work, and the sign-off |
| No one on the staff list | An entry in the same list: live accounts without an owner, to be given one or removed |
| Exports | Load, paste or edit ten kinds of CSV export, set when each was taken, choose the main sign-in and what reaches member records |

## Why it is built this way

- **Sent is not done.** A removal counts only when an export taken after it shows it. An export older than the last day proves nothing either way.
- **A missing row can be a bad export.** If a leaver's row is gone but accounts of current staff are gone too, the export is treated as cut short.
- **Closing the main sign-in is not the end.** Accounts with their own password, mail forwards, app grants, shared passwords and devices are each judged by their own rule. An account status the app does not know counts as open.
- **Order follows from the data.** The last administrator is not removed before a replacement is named, and the replacement must be staying, have an account and use a second factor. Before a planned exit, automated jobs move first. After the last day they never delay the cut.
- **Some gaps cannot be accepted.** An encrypted laptop waiting for its wipe can be accepted for up to 30 days with a reason. An unencrypted one cannot.

![The platform holds a removal until the open visits have a new owner](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leaver-access-closeout/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  S[FastAPI: page and /health] -->|static files| B
  subgraph B[Browser tab]
    C[CSV exports] --> P[Column checks] --> M[Match accounts to people]
    M --> J[Judge each way in] --> O[Order of work]
    O --> PS[PowerShell script]
    O -->|newer exports| C
    J --> R[Sign-off and closing record]
  end
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, React 18, Vite |
| Server | Python 3.11, FastAPI, uvicorn; it only serves the page |
| Generated script | PowerShell with Microsoft Graph cmdlets, GAM and the Slack SCIM API |
| Tests | Vitest for the rules, pytest for the server |

## Run it

Needs Docker, or Node 22 and Python 3.11.

```bash
docker build -t leaver-access-closeout .
docker run -p 8080:8080 leaver-access-closeout
```

Then open http://localhost:8080. For the tests:

```bash
(cd web && npm ci && npm test)
pip install -e ".[dev]" && pytest -q
```

## Technical details

- **Privacy:** exports are read in the browser. The page's content policy sets `connect-src 'none'`, so its code cannot send them on. The work is kept in the tab's session storage and goes when the tab closes. Visitors never see each other's data.
- **Your own files:** press **Start empty with my own files**, then **Load export files**. Files are told apart by their columns. A file with a missing column or a repeated account is refused and the reason is named. UTF-8 and UTF-16 are read, up to 10 MB each.
- **Script:** **Download script (PowerShell)** holds only the steps that are ready. A failed step does not stop the others. Care platform, shared password and hand-over steps stay manual. It has not been run against a real tenant.
- **Sample company:** **Carry out ready steps** changes invented tables in the browser. With your own files the button is **Mark ready steps as sent**, and nothing is changed anywhere.
- **Closing record:** a CSV with each way in, its result, the export and line, the time it was taken and the file's SHA-256.
- **Limits:** times without a zone are read as they stand, so keep all exports in one time zone. The care platform columns are invented. Entra ID and Google Workspace are treated as two separate passwords. Automated jobs and shared logins are only as complete as the lists you load.
- **Not included:** live connections to admin systems, sign-in, shared storage, new-hire onboarding.
