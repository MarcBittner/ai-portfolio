# Server move check: what breaks, and can you still go back?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://server-move-rollback-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white)](https://developer.hashicorp.com/terraform)

An old Windows server moves to Azure on a Saturday night, and its documentation is thin. Some of what it needs
shows up weeks later, when the old server is gone. This app reads the server's own files and the Terraform plan,
and says what will break, when somebody would notice, and until when there is a way back.

**Live demo: [server-move-rollback-check-demo.tanglement.dev](https://server-move-rollback-check-demo.tanglement.dev)**

The server, its names, addresses and files are invented.

![The verdict, the first finding, and the night with its way back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/server-move-rollback-check/docs/screenshot.png)

## Try it

1. Read the red box: **NO GO**, 4 things stop this move. In the first card a month-end export is blocked. It runs on 31 January, 8 days after the old server is switched off. Press **Allow port 445 to 10.20.6.17 only**. The Terraform rule appears under **Changes to carry back**.
2. `rates.corp.example` leads to another machine after the move, and the smoke test would pass. Press **Carry the hosts line over**.
3. Terraform would replace the public address that partners know. Press **Write the real zones into the code**.
4. The way back ends at 01:30, and the window at 01:00. Press **Lower the DNS TTL to 300 seconds**. The old server is now back at 00:40, and the verdict changes to **GO**, with two things to check by hand.
5. Under **The night, and the way back**, press any step to see the undo steps with their times.

## What it does

| Part | What it does |
|---|---|
| What stands in the way | One card for each problem: the rule or line behind it, for a broken connection when you would find out, and a fix where there is a safe one |
| The night, and the way back | The cutover steps, and for each step when the old server would serve users again |
| What the old server talks to | Connections from five files in one table, compared with the wiki page and the firewall rules |
| Smoke test for the new server | A PowerShell script that tries the port and, for internal names, the address |
| Files | Paste, edit or open your own files and check again |

## Why it is built this way

- **A broken connection says when you would notice.** A connection that only a monthly task uses fails at month-end, not in the smoke test. The limit: a script that is not pasted is listed as not read, and its connections are missing.
- **The firewall is judged from the plan.** The code walks the security rules by priority, then the Azure defaults. The limit: if a rule uses a service tag or a value the plan leaves open, the answer is "Check by hand".
- **An open port is not enough.** The old hosts file can send a name to one machine and company DNS to another. Both answer. The limit: it knows only the DNS answers you write into the move sheet.
- **The way back uses rehearsed times.** DNS caches expire while the other undo steps run, so the later of the two counts. If the old server is switched off before that, the move is stopped. The limit: the minutes are yours, and the clock does not guess delays.
- **A fix changes a copy.** You carry the text to your repository and run the plan again. The limit: the new verdict is a forecast until you do.

![After the fixes: GO with open checks, and the Terraform to carry back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/server-move-rollback-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Page: HTML, CSS, JavaScript] -->|files| A[FastAPI: main.py]
  A --> C[check.py: findings]
  C --> S[scan.py: files of the old server]
  C --> F[firewall.py: rules from the plan]
  C --> K[clock.py: the way back]
  C --> T[schedule.py: next task run]
  A --> X[fixes.py: changed copy and text]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript without a build step |
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic, PyYAML |
| Sample network | Terraform with the azurerm provider, planned by `terraform test` against a mock |
| Tests | pytest, ruff, python-hcl2 |
| Container | Docker |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/server-move-rollback-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn movecheck.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the server stores no files. The browser tab keeps them until it is closed. Passwords in known places are masked in the evidence, but take them out first.
- **Limits:** 3 MB in all, one server (`security_groups` names its groups if the plan has more), one `web.config` at a time, TCP only, English `schtasks` output. Clock changes are ignored.
- **Data:** `sample/terraform` is the code behind the sample plan. A mock does not know which fields force a replacement, so `sample/build_plan.py` marks the one on the public address.
- **Tests:** firewall, clock and schedule cases are worked out by hand in the test files.
- **Left out:** routes, DNS inside Azure, sign-in and a live connection to Azure.
- **Duties:** connection logs hold addresses of staff computers. Treat them as personal data.
