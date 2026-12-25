# Rehearse a database move and the way back

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://mysql-rds-cutover-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MariaDB](https://img.shields.io/badge/MariaDB-003545?logo=mariadb&logoColor=white)](https://mariadb.org/)

Moving a live database to a cloud service raises two fears: losing records in the switch, and
being unable to go back. This app rehearses the move on two real database servers while test
sign-ups keep arriving, then says GO or NO-GO from what the servers hold.

**Live demo: [mysql-rds-cutover-rehearsal-demo.tanglement.dev](https://mysql-rds-cutover-rehearsal-demo.tanglement.dev)**

The supporters, petitions and sign-ups are invented.

![A rehearsal result with each step and what the servers showed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mysql-rds-cutover-rehearsal/docs/main.webp)

## Try it

1. A worry about going back is already typed in. Press **Read my worry and rehearse it**. The page says which failure it picked. For that worry it should be a missing way back, which ends in NO-GO.
2. Press **A forgotten cron job on the old box keeps inserting rows**. The job has admin rights, so read-only does not stop it. The old server moves after the freeze and the run aborts.
3. Press **Or just run a clean cutover**. It ends in GO.
4. Under the result, read the model's view of the step log and the note to the client. Press **RDS runbook** or **Ansible playbook** to see the plan for the real move.
5. Press **Will the AWS bill be higher?**. Nothing is run, because it matches no failure the app can create.

## What it does

The app has one screen.

| Part | What it does |
|---|---|
| What are you worried about? | Turns plain words into one of the failures or a clean run, or says it is unknown |
| The rehearsal | Shows each step, pass or fail, with the evidence from the servers |
| Model read of the log | A model names the cause from the log and drafts a client note |
| Runbook for the real move | Commands for RDS for MySQL, and a playbook for the freeze, drain and abort steps |
| How well are worries read? | Tests the keyword reader or the model on 16 labelled worries |

The failures are: a replica far behind, two copies that differ, a job still writing to the old server, and no way back. A clean run is the fifth choice.

## How the AI is kept honest

- **The servers decide the verdict.** The model has no part in GO or NO-GO.
- **The model picks from a closed list.** When reading a worry, a reply that does not name exactly one listed choice is replaced by a keyword reader. A listed but wrong choice is accepted.
- **Digits in the client note are checked.** The digits in the note shown must appear in the measured facts. Its words are not checked.
- **A failed rollback check is a NO-GO.** Before the app goes back, the old server must follow the new one and hold each accepted sign-up. This is tested on MariaDB, not on RDS.

![A failed check that stopped the move](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/mysql-rds-cutover-rehearsal/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI service]
  A --> E[Rehearsal engine]
  W[Test sign-up writer] --> O[(MariaDB old server)]
  E --> O
  E --> N[(MariaDB stand-in for RDS)]
  W --> N
  O -->|replication| N
  N -->|way back| O
  A -->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python 3.11+, FastAPI, Pydantic, Uvicorn, PyMySQL |
| Database | Two MariaDB servers in one container |
| Page | One static HTML file |
| Model | Optional, through a gateway address in `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Docker. The image installs MariaDB and the service.

```bash
cd projects/mysql-rds-cutover-rehearsal
docker build -t cutover .
docker run -p 8080:8080 cutover
```

Then open http://127.0.0.1:8080. Without `LLM_GATEWAY_URL`, the keyword reader picks the failure and the note states the measured facts.

## Technical details

- **Sequence:** check the schema, copy with `mariadb-dump`, replicate, freeze the old server, wait for the copy to catch up, confirm the old server did not move, compare checksums, set up the way back, switch, then roll back. A failed check before the switch reopens the old server.
- **Schema check:** it warns about a table that is not InnoDB or has no primary key. The warning does not stop the run.
- **Data:** 3,000 supporters. Timings show the order of events, not how long a large database would take.
- **Tests:** with `pip install -e ".[dev]"` and `pytest -q`, the end-to-end tests need `mariadb-server` and are skipped without it.
- **Limits:** MariaDB differs from MySQL and RDS in its GTID syntax and procedures. The generated commands have not been run against AWS. One rehearsal runs at a time.
