# Which system of a bought newspaper moves next?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://newspaper-system-move-rehearsal.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![aiohttp](https://img.shields.io/badge/aiohttp-2C5BB4?logo=aiohttp&logoColor=white)](https://docs.aiohttp.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A company that buys a newspaper has to move its computer systems to Amazon's cloud (AWS) without
readers noticing. This app proposes the order, then runs each move while requests keep coming, and
counts every one that fails.

**Live demo: [newspaper-system-move-rehearsal.demo.tanglement.ai](https://newspaper-system-move-rehearsal.demo.tanglement.ai)**

The newspaper, its readers, its bills and its risk levels are made up.

![A move that went back by itself, with the requests counted](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/newspaper-system-move-rehearsal/docs/screenshot.png)

## Try it

1. Press **Move the next one: Photo storage**. For about 10 seconds the counters show who answered: the old place or the new one. It ends with "moved. No errors in 640 requests to all eight systems."
2. Press **Move only Subscriptions**. Reader sign-in stays behind. Paying readers are blocked, and the move goes back by itself. The page says how many requests failed and for how long.
3. Press **Move the next one: Mail**, and while it runs press **Make the new place fail**. Again it goes back, with 0 errors afterwards.
   **Move it now, before its turn** on any other system works too: nothing breaks, because only the shared reader table is a hard rule.
4. Press **Start over** to start again. **Show a 4-step tour** opens a short tour.

## What it does

| Part | What it does |
|---|---|
| The order, and why | Eight systems, each with the reason for its place |
| Move the next one | Copies the data, sends 5%, 25%, then 100% of requests to the new side, then stops updating the old copy |
| Going back | After 3 failed requests, or any failure left at the end, the old side answers again |
| Counters and result | Who answered, errors, how long, and whether new subscribers can still read |
| Move it now, before its turn | Moves a system early. Nothing breaks; the result counts how often a system had to ask one on the other side |
| Cost per month | A made-up bill today beside AWS list prices for made-up sizes |

## Why it is built this way

- **Errors are counted, not drawn.** Each move starts an old server, a new server and a switch on local ports. Readers' requests go over HTTP, and the numbers come from the answers.
- **The paywall failure is not scripted.** Each side has its own SQLite tables. During a move every write goes to both. When that stops, a side left behind reads an old list of who has paid.
- **The order comes from the facts the servers run on.** One list says what each system calls and writes. Two writers of one table move together; that rule is hard. Called systems and low risk go first out of caution: calls between the sides cost nothing here.
- **Going back keeps new subscribers.** The switch holds the moving systems, brings over rows that only the new side has, then sends requests to the old side. A test runs 50 moves and checks every new subscriber.

![The order with the reason for each place](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/newspaper-system-move-rehearsal/docs/detail.png)

## Who runs it this way

These AWS documents describe the method. Opened 2026-12-31.

- [Wave planning](https://docs.aws.amazon.com/prescriptive-guidance/latest/large-migration-portfolio-playbook/wave-planning.html): group what depends on each other, such as by a shared database, and start with a few simple ones.
- [Weighted target groups](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/rule-action-types.html): a load balancer splits requests between two targets by weight.
- [Automatic rollback](https://docs.aws.amazon.com/codedeploy/latest/userguide/deployments-rollback-and-redeploy.html): a deployment can roll back when it fails or a threshold is met.

CloudFront's [continuous deployment](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/working-with-staging-distribution-continuous-deployment-policy.html) sends at most 15% by weight to the new setup, so it cannot make these steps alone. Its [origin failover](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/high_availability_origin_failover.html) covers only reading requests, so a subscription would not fail over.

**The switch here stands in for CloudFront and the load balancer. No AWS service runs in this demo.**

## Architecture

```mermaid
flowchart LR
  B[Browser] --> W[aiohttp page and API]
  W --> P[plan.py: order]
  W --> M[move.py: load and going back]
  M --> S[switch.py: share per system]
  S --> O[old server + SQLite]
  S --> N[new server + SQLite]
  O <-. writes during a move .-> N
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| Server, switch and load | Python 3.11, aiohttp |
| Data | SQLite in memory, one database per side |
| Tests | pytest, ruff |
| Container | Docker, python:3.11-slim |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/newspaper-system-move-rehearsal
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m movedesk
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** nothing a visitor types is taken in. Reader addresses are generated and use example.org.
- **Limits:** four moves run at once, each is stopped after 60 seconds, and results are dropped a minute later. Which systems have moved lives only in the open page.
- **Data:** each move starts from fresh sample tables, so data does not carry from one move to the next.
- **Tests:** the order, clean, split, broken and early moves, and 50 moves with subscribers.
- **Assumptions:** the two sides can call each other over a link. Calls cross it without delay or failure here.
- **Left out:** real AWS resources, infrastructure code, network, identity and retiring old servers, to keep to one job.
- **Costs:** prices are from the AWS price list, linked on the page. Data sent out, backups and mailboxes are not counted.
- **Main choice:** writes go to both sides while the request waits. The option not taken, copying changes afterwards, is faster but can lose the newest rows.
- **At ten times the size:** database replication replaces writing twice, and the switch becomes a managed service.
- **Legal duties:** no personal data is held. A real move of a reader list would need a privacy review first.
