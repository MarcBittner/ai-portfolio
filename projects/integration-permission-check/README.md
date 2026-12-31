# Check what an automation may do in Microsoft 365

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://integration-permission-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Before a new automation goes into a company's email, calendar and files, someone has to say yes to
what it may read and change. This app shows which permissions its code needs, which are too wide,
and the smallest set that still works.

**Live demo: [integration-permission-check-demo.tanglement.dev](https://integration-permission-check-demo.tanglement.dev)**

The four automations are made up. No real Microsoft 365 is connected.

![Verdicts for each permission an invoice filing automation asks for](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/integration-permission-check/docs/screenshot.png)

## Try it

1. Leave **Automation** on the invoice one and press **Check this automation**. It asks for 4 permissions: 1 needed, 1 too wide, 2 not needed.
2. Press **Use the smallest set**. All 3 calls still pass, with `Mail.Read` and `Files.ReadWrite.All`.
3. Press **Take out** beside `Mail.Read`. The two mail calls are now refused, and each names a permission that would do.
4. Choose **Sets up a new starter's account** and press **Check this automation**. One call is unknown: the published list has no entry for it, so it is not allowed.

## What it does

| Part | What it does |
|---|---|
| Automation | One of four samples, each with its calls and the permissions it asks for |
| What it asks for | Marks each permission needed, too wide or not needed, and says if it reads or changes data |
| Smallest set | The permissions that let every listed call through, which may include one nobody asked for |
| Its calls, checked | Each call as pass, refused or unknown, against what is held now |
| Take out | Removes one permission and checks every call again |

## Who runs it this way

Microsoft tells developers to request the least privileged permission their app needs
([permissions reference](https://learn.microsoft.com/en-us/graph/permissions-reference)). The list
behind that advice is public:
[permissions.json](https://raw.githubusercontent.com/microsoftgraph/microsoft-graph-devx-content/master/permissions/new/permissions.json),
MIT licence. It names, for each call, the permissions that allow it and marks the least privileged.

## Why it is built this way

- **Verdicts come from the published file.** A cut of it, with date, checksum and licence, is in `src/permcheck/data/`. There is no hand-made table of who may call what.
- **The smallest set is searched, not guessed.** Only permissions the file marks least privileged may be picked. Among sets that cover every call, the one with fewest that change data wins, then the fewest, then the lowest privilege level.
- **Unknown is never allowed.** A call with no entry is reported as unknown, whatever is held.
- **Reads or changes follows the name.** Microsoft names permissions resource, operation, constraint ([naming pattern](https://learn.microsoft.com/en-us/graph/permissions-overview)). Only `Read` and `ReadBasic` count as reading.
- **Nothing is stored.** The page sends what is held with every check, so visitors cannot change each other's view.

![Calls refused after a needed permission is taken out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/integration-permission-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|automation and permissions held| A[FastAPI]
  A --> C[check.py]
  S[samples.py] --> C
  J[(cut of permissions.json)] --> C
  T[tools/cut_permissions.py] --> J
  C -->|verdicts and call results| B
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | HTML, CSS and JavaScript, no build step |
| Data | One JSON file, read at start |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m permcheck   # http://localhost:8080
```

## Technical details

- **Privacy:** no sign-in, no storage, no access log. The page sends only a sample name and permission names.
- **Limits:** app-only permissions only. Restricting an app to some mailboxes or sites is not checked ([Exchange setting](https://learn.microsoft.com/en-us/exchange/permissions-exo/application-rbac)).
- **The list is Microsoft's:** where it names only the read permission for a call, a write permission is refused here even if a live tenant accepts it.
- **Documentation can differ:** some Microsoft call pages name a narrower permission than the file does. This page follows the file.
- **Fields are not checked:** a narrow permission such as `Calendars.ReadBasic` returns less data. Check the code does not need the rest.
- **Data:** samples are made up. The cut holds only what they use.
- **Tests:** verdicts, smallest set, refusal, unknown call, bad input and visitor separation.
- **Assumptions:** the automations run with nobody signed in, and the call lists are complete.
- **Left out:** a live tenant, sign-in, risk scores, approvals and a language model. None is needed to answer the question.
- **Main choice:** check a written list of calls. Not taken: reading calls out of source code, which misses calls built at run time.
- **At ten times the size:** replace the brute force search with a set cover solver and load the whole file.
- **People's data:** none is held, so no data duties arise here. A live version reading tenant sign-in logs would.
