# managed-service-fleet-desk

![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)

A platform team sells Kubernetes and builds simple managed services on top of open-source software: PostgreSQL, Kafka, Valkey, ClickHouse. This desk shows the three jobs that come with that. Offer a component as a service product teams can ask for in six fields. Hold every team's service to the same standards. Roll a new Kubernetes version across the fleet without breaking those services.

**Live:** https://managed-service-fleet-desk-demo.tanglement.ai (synthetic fleet of 3 clusters and 5 team services; nothing touches a real cluster)

## Try this (about 3 minutes)

1. **Offer a component.** `orders-db` (PostgreSQL) is loaded. Press *Check against platform standards*: it breaks five standards (one replica, no backups, no TLS, a public endpoint, an end-of-life version). Press *Apply platform defaults and render files* to get the checked custom resource, pod disruption budget and network policy, and the monthly price.
2. **Hold every team to the standards.** Press *Audit all 5 services*: the matrix shows who fails which of seven standards (74.3% conformance). Tick S1 to S3, audit again, then tick all seven. Conformance reaches 100%, with some services moved to a cluster their operator supports and that has room.
3. **Roll a Kubernetes version.** Press `region-a-prod: 1.29 to 1.30`: blocked, because `orders-db` runs a single replica and would go down while its node drains. Tick *standards adopted first* and press it again: a plan in waves of 4 nodes. Try `region-c-edge`: blocked, because two operators do not support the next version and only 3 CPU are spare. The 1.29 to 1.31 button is refused for skipping a minor version.

## Why it is built this way

- **Defaults, not forms.** A team picks a component, a size and a cluster. Version, backups, TLS, disruption budget and network policy come from the platform.
- **One rulebook.** The same seven checks run on a single request, on the whole fleet and before an upgrade, so a standard is written once.
- **Upgrades are planned against what runs on the cluster.** The plan reads each service's operator compatibility, replica count and the spare capacity to drain a node.
- **No model in the loop.** Every verdict is plain Python with tests.

## Technical details

Python 3.11, FastAPI and one static page. `standards.py` holds the seven checks and their fixes, `placement.py` the best-fit cluster and price, `upgrade.py` the version-skew, operator-range, single-replica and drain-capacity rules and the wave plan, `render.py` the manifests. Endpoints: `GET /health`, `GET /api/catalog`, `POST /api/check`, `/api/fix`, `/api/audit`, `/api/upgrade`. Stateless; the fleet is a fixed fixture in `model.py`. Tests: `./run.sh setup && ./run.sh test`.
