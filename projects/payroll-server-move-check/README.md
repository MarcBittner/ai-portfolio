# Can payroll move to the new servers tonight?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payroll-server-move-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A hospital is moving its payroll and staff system to new servers. A restored copy brings the old system's
settings with it, so a test message can say "Success" because the old server passed it on. This app checks
the copy, sends test messages and reads the logs to answer Go or No-go.

**Live demo: [payroll-server-move-check-demo.tanglement.dev](https://payroll-server-move-check-demo.tanglement.dev)**

The hospital, staff and figures are made up. PeopleSoft and Oracle Database do not run here.

![The verdict and the four checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payroll-server-move-check/docs/screenshot.png)

## Try it

1. Keep **The old server, as it came with the copy** and press **Check the new servers**. You see **NO-GO**: the bank's message was answered through the old server.
2. Open **Connections**. The bank's message number is in the old gateway's log, and its answer is still Success. A gateway is the program that passes messages on.
3. Choose **New server 1, directly** and press the button. You see **GO WITH ONE OPEN POINT**, with a line for the run sheet: payment files stop if that server stops.
4. Choose **The shared address in front of both new servers** and press again. You see **GO**. With new server 1 stopped, the message arrives through new gateway 2.

**Show me in 4 steps** walks the same path. **Reset sample data** brings back the first view.

## What it does

| Part | What it checks |
|---|---|
| Records | 120 tables and 50,000 rows against a list of row counts and checksums written in the same read as the copy. Rows added since are shown apart. |
| Waiting jobs | Every waiting job is held on one side and set to run on the other, on a job server that exists. |
| Servers | Each role (web, application, job server, database) has two places in different fault domains, which are groups of hardware that do not fail together. This is a list that is checked, not machines. |
| Connections | Six test messages, sent three times: all servers up, then each new server stopped in turn. |

Each line opens to show its evidence.

## Why it is built this way

- **An answer is not proof.** A connection is good only if the partner got the message number once, a new gateway logged it and the old gateway did not. The logs are read because the old server is still live.
- **The old server is never stopped.** The server code refuses to stop anything but new server 1 and 2. A test checks it.
- **Compared with the copy, not with today.** People kept working after the copy, so the list from the copy moment is the reference. A checksum also finds a name cut by one letter, which a row count cannot.
- **No green light without a full run.** The verdict needs the script's exit code (0 go, 1 open point, 2 no-go) and its verdict line. A timeout or crash gives NO-GO with "could not be checked".
- **Every result is measured.** The address is read from the database on each press, and your choice changes only that press's own copy.

The count on the page: 40 practice copies with the right answer written down first. Rules were fixed on a
first set; these figures come from seed 2027, run on the rules of commit `840bdac2e`.

| Result | Count |
|---|---|
| Planted faults found with the right reason | 30 of 30 |
| Planted faults missed | 0 of 30 |
| Clean copies stopped without cause | 0 of 10 |
| Connection faults where the ping alone said Success | 12 of 15 |

The ping is not wrong there. It answers another question: whether something answers.

![The message log behind Connections](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payroll-server-move-check/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[Page] -->|POST /api/check| A[FastAPI]
  A -->|copy and one UPDATE| D[(SQLite: old and new)]
  A --> S[cutover-check.sh]
  S -->|.sql files| D
  S -->|test message| L[Load balancer]
  S -->|test message| G[Old and new gateways]
  L --> G
  G --> X[Six partners]
  S -->|reads| LOG[Access logs]
```

The gateways, load balancer and partners are small HTTP servers on loopback addresses, run as threads in one process.

## Stack

| Layer | Choice |
|---|---|
| Check | Bash script with strict mode, SQL files |
| App | Python 3.11, FastAPI, Uvicorn, plain HTML and JavaScript |
| Data | SQLite |
| Tests | pytest; sqlglot parses each `.sql` file as Oracle SQL |

## Run it

Needs Linux, Bash and Python 3.11.

```bash
pip install -e ".[dev]"
ruff check src tests && pytest -q
python -m paymove.count --seed 2027
python -m uvicorn paymove.main:app --port 8080
```

## Who runs it this way

The design follows these public documents. The network used for building refused these two sites, so the
pages **were not opened**. Read them there before relying on the design.

- [Administering integration gateways](https://docs.oracle.com/cd/F82753_01/pt860pbr3/eng/pt/tiba/AdministeringIntegrationGateways-497f74.html): the gateway address as a stored setting.
- [Pinging nodes](https://docs.oracle.com/cd/F86650_01/pt859pbr5/eng/pt/tiba/PingingNodes-e37fde.html): what a node ping checks.
- [Gateways behind a load balancer](https://docs.oracle.com/cd/F86650_01/pt859pbr5/eng/pt/tiba/ConfiguringIntegrationGatewaysforLoadBalancingWhenUsingThird-PartySoftware-fe7e17.html).
- [Process status](https://docs.oracle.com/cd/G41075_01/pt862pbr3/eng/pt/tprs/ViewingtheStatusofProcesses-c07165.html): queued jobs wait for the Process Scheduler, which runs them.
- [Lift and shift](https://docs.oracle.com/cd/G41326_01/pcd91pbr20/eng/pcd/cmif/UnderstandingTheLiftAndShiftProcess.html) and [Data Pump export](https://docs.oracle.com/en/database/oracle/oracle-database/26/sutil/parameters-available-command-line-mode-export-oracle-data-pump.html).
- [Redundant servers over fault domains](https://docs.oracle.com/en/solutions/learn-migrate-peoplesoft-oci/architectures-that-meet-workload-requirements-tpzmd.html).
- [A hosting firm's notes on cloning](https://www.rackspace.com/blogs/rackspace-best-practices-to-clone-a-peoplesoft-environment/): gateway and node tables need editing after a restore.

## What changes on a real system

| Here | On a real system |
|---|---|
| SQLite copy | Data Pump with `FLASHBACK_SCN`, or RMAN |
| `ORA_HASH` stand-in | Oracle's `ORA_HASH`; the numbers differ |
| Own access logs | The real gateway logs |
| Test message of type ping | Node status ping |
| Server list table | The real server inventory |

Nothing was run on Oracle Database, PeopleSoft or Oracle Cloud. For today's projects, check Oracle's advice
on the database step before choosing this older lift and shift way.

## Technical details

- **Privacy:** no sign-in and no typed input. Each press works on its own temporary copy, deleted afterwards.
- **Limits:** presses run one at a time, a few seconds each. After 20 seconds of waiting a visitor is asked to press again. The script is stopped at 10 seconds.
- **Data and tests:** built from a fixed seed. Tests cover the three choices, each fault, timeouts, a crash mid-test and two visitors at once.
- **Names:** `PSGATEWAY`, `PSMSGNODEDEFN`, `PSPRCSRQST` and `PSIBRTNGDEFN` are meant as PeopleSoft's tables; their column names here are ours and unconfirmed. `CUT_` tables, `BW_` names and the `OUTSIDE` gateway are made up.
- **Run status:** 4 hold, 5 queued, 7 processing, 9 success. Seen in search results only; check `PSXLATITEM`.
- **Stand-ins:** `send.py` replaces curl, `sqlrun.py` replaces a database client, a hosts file replaces DNS.
- **Assumption:** the partners log what they receive, and their logs can be read.
- **Left out:** a plan for the whole move, Terraform, a network drawing, cost and a way back. One question is answered.
- **Main choice:** read both sides' logs. Not taken: stop the old server and see what fails, which is unsafe while it is live.
- **Weakest point:** the same builder wrote the faults and the checks, so the count does not cover unplanned faults.
- **At ten times the size:** checksum tables in parallel and in chunks, and search logs by time window.
- **People's data:** none here. A real run reads staff pay and bank records, which should stay where the system is held. Check the local legal duties first; none were researched.
