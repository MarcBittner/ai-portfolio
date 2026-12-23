# data-cluster-care-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://data-cluster-care-desk-demo.tanglement.dev

![fleet of client platforms and the findings for one of them](docs/screenshot.png)

A support team keeps other companies' search, cache and message systems (Elasticsearch, Redis, Kafka) running. This desk shows which client platform is at risk, what to change, in what order, how to back each change out, and which alerts are only noise. All clients and readings are invented, and nothing is run against a real system.

## Try it

1. Open the page. It reads **3 of 4 client platforms need work**, and **Larkspur Clinics** is open: a Redis holding sessions is nearly full, is allowed to evict them, and does not persist writes.
2. Press the **Tidewell Retail** row. The finding **Consumers are falling behind** gives the hours left before unread Kafka messages start to be deleted.
3. Press the **Bramblewick Freight** row, then **Build maintenance plan**. The snapshot comes first, the rehearsal reads **5 findings before, 0 after**, and below are an Ansible playbook (**Download playbook**) and an update for the client.
4. Under **Readings**, change `"snapshot_age_hours": 97` to `2` and press **Re-run checks**. **No recent snapshot** is gone. Press **Reset readings** to put it back.
5. See **Alert hygiene, last 30 days**: the CPU alert fired 140 times and never needed action, so the verdict is **remove**.

## Why it is built this way

- Rules in code, not a model, decide what is wrong. An on-call engineer can read the threshold behind every finding.
- Each finding carries its own precheck, change, check and way back, so the plan cannot drift from what was found.
- The plan is rehearsed by applying its expected effect to a copy of the readings and running the same checks again. This tests that the steps cover the findings, not that they will work on a real cluster.
- The playbook pauses before every step, and steps a person has to do (resizing disks, reindexing) are pauses, not pretend automation.

## Technical details

- Python 3.11, FastAPI (`/docs`), one static page, no database. Requests are stateless, so visitors cannot affect each other.
- `checks.py` holds the rules per engine, `plan.py` builds the Ansible YAML and client update, `slo.py` does error budget, alert verdicts, the Prometheus burn-rate rule and the disk forecast. The rule expects `sli:error_ratio` recording rules that you would define.
- Readings are validated, and unknown fields or unsafe topic names are refused.
- Tests: pytest covers rule thresholds, step order, that every playbook parses and every plan clears its findings, and refused input.
- Not included: collectors that read live clusters, sign-in, approvals, running the playbook.

```sh
docker build -t data-cluster-care-desk . && docker run -p 8080:8080 data-cluster-care-desk
```
