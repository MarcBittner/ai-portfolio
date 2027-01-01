# Break a card payment service and count what survives

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://payment-service-break-drill.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Ansible](https://img.shields.io/badge/Ansible-EE0000?logo=ansible&logoColor=white)](https://docs.ansible.com/)
[![MariaDB](https://img.shields.io/badge/MariaDB-003545?logo=mariadb&logoColor=white)](https://mariadb.org/)
[![Nginx](https://img.shields.io/badge/Nginx-009639?logo=nginx&logoColor=white)](https://nginx.org/)

If you run card payments and lose a server or data now: how long are you down, what is lost, and can you show the auditor? This page breaks a small, running payment service and answers with counts from that run.

**Live demo: [payment-service-break-drill.demo.tanglement.ai](https://payment-service-break-drill.demo.tanglement.ai)**

All payments, targets and certificates are made up. One small server stands in for AWS: no AWS account or RDS is used.

![The payment service with each part alive, the choice of failure and one button](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payment-service-break-drill/docs/screenshot.png)

## Try it

1. Press **Take the primary database away**. You see **Promise kept**, the time down, and no payment lost or doubled.
2. Set **Also switch off a protection?** to **The replica falls 5 seconds behind** and press again. **Promise broken**: accepted payments are lost, and the step **How far behind is the replica?** failed.
3. Set **What fails?** to **Somebody deletes the payments table**, then choose **No copy of the change log is kept** and press **Delete the payments table**. Payments taken after the backup are gone.
4. Open the step **Find who deleted the table in the audit log**. You see the log line, the Ansible task and the PCI DSS requirement it is evidence for.

## What it does

| Part | What it does |
|---|---|
| Service picture | Nginx, two application copies, primary database, replica, backup and change log copy, each up or down |
| Counter | Payments the shop was told were accepted |
| What fails? | Primary database lost, payments table deleted, one application server stopped, or certificate expired |
| Result | Time down, payments accepted, lost and doubled, against the made-up promise |
| Steps | Each with its log line, its Ansible task and, where one applies, a PCI DSS requirement |

## Who runs it this way

- [Amazon RDS point-in-time restore](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PIT.html) restores to a chosen time into a new instance.
- The [AWS reliability guidance](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/plan-for-disaster-recovery-dr.html) says to set recovery targets and test that recovery.
- [Principles of chaos engineering](https://principlesofchaos.org/) says to break things on purpose and compare with the steady state.

## Why it is built this way

- **Nothing is drawn.** The database process is killed, the table is dropped, and an expired certificate is served to a client that checks it.
- **A commit waits for the replica.** Semi-synchronous replication holds the answer until the replica has the change, and gives up after one second. The failover then reports whether it had given up.
- **A payment sent twice is stored once.** Each payment carries its own key, and the database refuses a second row with it.
- **The old primary cannot take writes again.** The playbook fences it before it restarts, then proves a write is refused.
- **A backup is loaded before it is trusted.** The deleted-table drill test-restores it first, unless you choose the run where nobody did.

![The steps of a restore with one step open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/payment-service-break-drill/docs/detail.png)

## On AWS

| Step here | AWS service | What changes |
|---|---|---|
| Move to the replica | [RDS Multi-AZ failover](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.MultiAZ.Failover.html) | AWS switches itself, typically in 60 to 120 seconds |
| Restore before the deletion | [RDS point-in-time restore](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PIT.html) | Logs upload every five minutes, so recent changes can be out of reach |
| Route around a dead server | [Load balancer health checks](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html), [Auto Scaling](https://docs.aws.amazon.com/autoscaling/ec2/userguide/health-checks-overview.html) | The server is replaced |
| Replace the certificate | [Certificate Manager](https://docs.aws.amazon.com/acm/latest/userguide/managed-renewal.html) | Can renew by itself with DNS validation |

PCI DSS numbers and wording come from [AWS's sample mapping for version 4.0](https://docs.aws.amazon.com/config/latest/developerguide/operational-best-practices-for-pci-dss-v4-excluding-global-resource-types.html). "Evidence for" does not mean compliant.

## Architecture

```mermaid
flowchart LR
  B[Browser] --> W[web.py] --> D[drill.py]
  D -->|test payments over TLS| N[Nginx]
  N --> A[Two app.py copies] --> P[(MariaDB primary)]
  P -->|semi-sync| R[(MariaDB replica)]
  P --> L[Change log copy]
  D --> Y[Ansible playbooks] --> P
  Y --> R
  Y --> X[(Restored MariaDB)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript, no build step |
| Server | Python 3.11 standard library, PyMySQL |
| Repair | ansible-core playbooks |
| Service under test | Nginx, MariaDB, mariadb-dump, mariadb-binlog, OpenSSL |
| Tests | pytest against real servers, ruff |
| Container | Docker, python:3.11-slim |

## Run it

Needs Docker.

```bash
cd projects/payment-service-break-drill
docker build -t break-drill .
docker run --rm -p 8080:8080 --memory 256m break-drill
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** visitors type nothing and no account exists. Each browser keeps only the id of its own run.
- **Limits:** one drill at a time. Payments arrive only while somebody watches.
- **Size:** every drill runs under a 256 MB limit on one CPU. Memory reaches that limit and the system drops cached files to stay under it; nothing was stopped for lack of memory.
- **Tests:** `pytest` runs real drills where MariaDB and Nginx are installed; CI runs `tests/live_check.py` on the container.
- **Assumptions:** the promise (60 seconds down, nothing lost or doubled) is made up.
- **Left out:** topping up a lagging replica from the change log copy, which would reduce the loss. Also zone or region loss, which one machine cannot show.
- **Main choice:** semi-synchronous replication. Not taken: plain asynchronous replication, which can lose payments even on a healthy day.
- **At ten times the size:** a text dump would restore too slowly. Use physical backups or the managed restore, and time it again.
- **Data and duties:** only made-up tokens, in a folder emptied at start. Real card data brings PCI DSS duties, and customer data the privacy law where customers live.
