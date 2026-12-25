# Joiner, mover and leaver automation

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://saas-endpoint-lifecycle-automation.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When someone starts, changes team or leaves, an IT team must give or take away accounts, apps
and laptops. This app reads that request as a sentence, turns it into an ordered plan and
applies it to a pretend company, holding some extra admin rights for a person to approve.

**Live demo: [saas-endpoint-lifecycle-automation.demo.tanglement.ai](https://saas-endpoint-lifecycle-automation.demo.tanglement.ai)**

The company and its people are invented. No real system is called.

![A new-hire plan with its steps and the rule behind each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/saas-endpoint-lifecycle-automation/docs/main.webp)

## Try it

1. Press **1. New hire (Support, Mac)**, then **Plan** if no plan shows. You get 15 steps across 5 systems.
2. Press **Apply with the device manager down**. It stops at the device step. Press **Retry**: finished steps are skipped and the rest run.
3. Press **Audit log**, then **Edit entry 3 by hand and verify**. The check reports the broken entry.
4. Press **Reset tenant**, then **2. New hire asking for admin**. Apply without ticking the reviewer box: the admin group is held. Tick it and apply again.
5. Try **4. Involuntary leaver on legal hold** and **5. Conflicting access**, then **Scan for drift** and **Eval**.

## What it does

| Part | What it does |
|---|---|
| Read by | Finds the kind of change, person, department, manager, computer and extra access |
| Plan and gates | Ordered steps with the rule behind each, and reasons to block or hold |
| Apply | Runs the steps, stops at a failure, can be retried |
| Audit log | One entry per attempted step, linked by hashes |
| Drift scan | Leavers still active, groups that are extra or missing, unapproved admin access and out-of-date devices |
| Scripts | Sample Python and PowerShell for the identity and Windows steps, not run |

## How the AI is kept honest

- **The model cannot change the plan.** With the model box ticked, its reading of three fields is only compared with the pattern reading, which is always used. It may write the approver note.
- **A doubtful note is thrown away.** A note longer than 300 characters, with a number other than the plan's counts, or with words such as done or approved is replaced. Numbers written as words are not checked.
- **Three extra rights are held, not refused.** Billing admin, Jira admin and identity super admin wait for the reviewer box while other steps run. Access that comes with a department is not held, and the demo does not check who ticks.
- **The audit log shows edits.** Each entry hashes the one before it. The hashes use no secret key, so someone who rewrites the whole chain is not detected.

![A held step for admin access waiting for the reviewer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/saas-endpoint-lifecycle-automation/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Pattern reader]
  A -->|optional| M[Model gateway]
  R --> P[Planner and gates]
  M -->|note only| B
  P --> X[Apply engine]
  X --> T[Pretend company in memory]
  X --> L[Hash-chained audit log]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic |
| Page | One static HTML file |
| Data | Sample company in code, with a copy in memory for each browser |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | pytest and a built-in evaluation |

## Run it

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m lifecycle.evaluate
uvicorn lifecycle.api:app --port 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Transfers:** the plan removes old groups and apps that the new role lacks. Slack channels from the old role are left in place.
- **Leavers:** the plan revokes sessions first. Under legal hold the mailbox is held and the laptop locked, not wiped.
- **Conflict rule:** a request for both finance payer and finance approver is blocked. For a new hire, the check reads only the rights in that request, not ones the account already holds.
- **Repeat changes:** finished steps are remembered for the whole session, so a later change can skip steps it needs. Press **Reset tenant** between stories.
- **Reader limits:** it works on word patterns, so unusual phrasing can be missed. The 27 labelled requests were written with the rules and do not measure real requests.
- **State:** at most 100 sessions, lost on restart.
- **Not included:** sign-in, real connectors and stored history.
