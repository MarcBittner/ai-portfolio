# Team move access planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://team-move-access-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When someone changes teams, whoever looks after the office software has to take old access away,
give new access and not let two risky rights meet. This app lists what goes, what comes and what a
person must decide, then changes six practice tools in a safe order.

**Live demo: [team-move-access-planner.demo.tanglement.ai](https://team-move-access-planner.demo.tanglement.ai)**

All people, teams, tools, grants and prices are made up.

![A move into Treasury with its three lists: ask a person, take away and give](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/team-move-access-planner/docs/screenshot.png)

## Try it

1. Leave **Who is moving** on *Dana Okoro* (Accounts payable to Treasury). **Take away** has 4 lines, **Give** has 3. **Enter a payment** goes first, because nobody may also release one.
2. Under **Ask a person**, answer **Take it away** for the ledger export that was given by hand. Leave the failure box ticked and press **Do it: change the tools**. The Mail and files tool answers with error 503. The page marks 1 step done, 1 failed and 2 not done.
3. Press **Do the rest**. The step already done is not sent again.
4. Press **Take old access away (Tue 19 Jan)**. The Tickets account closes, freeing $19 a month, and **Record for the auditor** has 8 lines.

## What it does

| Part | What it does |
|---|---|
| Who is moving | Four made-up people, each with an old team, a new team and a Monday date |
| Ask a person | Access that no team rule explains, with who gave it and when. You answer take or keep |
| Take away | Access the old team rule gave and the new one does not, with the day it goes |
| Give | What the new team rule adds, with any new license cost |
| What the six tools hold now | The person's groups and account in each tool, read back from the tool |
| Changes the tools received | Every write request each tool got for this person, with its answer |
| Record for the auditor | Who had what, from when, until when, why and who approved |

A license is the paid seat for one account. **Reset sample data** brings back the first visit.
**Tour** walks through the same four steps.

## Who runs it this way

Pages opened on 31 December 2026:

- A [public job-change workflow template](https://learn.microsoft.com/en-us/entra/id-governance/lifecycle-workflow-templates) has these tasks: tell the manager, schedule removal of old access packages (15 days by default), remove groups and request the new package. This app uses the same 15 days.
- The [overview of that feature](https://learn.microsoft.com/en-us/entra/id-governance/what-are-lifecycle-workflows) names the "mover": someone who moves between parts of an organization.
- [SCIM 2.0, RFC 7644](https://datatracker.ietf.org/doc/html/rfc7644), is the standard for managing users and groups between programs.
- [Separation of duty](https://csrc.nist.gov/glossary/term/separation_of_duty): no one person should hold enough rights to misuse a system alone.

## Why it is built this way

- **The new right is never given while its forbidden partner is held.** A right that clashes is removed first, with no hand-over. Before each grant the runner also asks the tool what the person holds, and refuses if the pair would form.
- **A hand-given right cannot be kept if it breaks the rule.** The page greys out **Keep it**, and the server refuses the request.
- **Running again is safe.** Before each write the runner reads the tool. A change that is already there is marked *already done* and not sent.
- **A stopped run resumes the same list.** The plan and your answers are frozen at the first press.
- **The record follows the tools.** A line is written only after a tool accepted the change, or showed it was already in place.

![A run that stopped at a tool error, with done and not done steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/team-move-access-planner/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> P[plan.py: team rules and the forbidden pair]
  A --> R[runner.py: ordered, repeatable steps]
  R -->|SCIM 2.0 over loopback HTTP| T[Six tool services]
  T --> M[(In memory, one copy per visitor)]
```

## Stack

| Layer | Choice |
|---|---|
| App and tool services | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Client to the tools | httpx |
| Screen | Plain HTML, CSS and JavaScript |
| Tests | pytest against the running tool services, ruff |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/team-move-access-planner
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
python -m teammove.main   # http://localhost:8080
```

## Technical details

- **Privacy:** no sign-in and no personal data. A random cookie keeps each visitor's copy apart, and no file is accepted or stored.
- **Limits:** the tools support only what this app needs: user lookup by name, create, activate, and group add or remove. The 300 most recently used visitor copies are kept, and a restart clears them.
- **Data:** people, teams, rules, the log of hand grants and prices are in `data.py`.
- **Tests:** they cover the lists, the forbidden pair, a tool error, a silent tool, running again, two visitors and the SCIM error shape.
- **Assumptions:** each team has one fixed rule set, and the new team lead approves. The 19 January step is pressed by hand, standing in for a scheduled job.
- **Left out:** sign-in, a staff chart, joiners and leavers, and real vendor connectors. The one job here is the move.
- **Main choice:** read the tool before each write. The option not taken was to trust a local log of sent requests, which is wrong when an answer is lost.
- **At ten times the size:** keep runs and the record in a database, queue the steps, page the group listings and filter by member.
- **Personal data in real use:** names and access records are personal data. Their place of storage, retention and access would follow the law where the staff are, and audit duties.
