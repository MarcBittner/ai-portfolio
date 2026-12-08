# azure-customer-stamp-auditor

Some platforms give every customer its own isolated environment in the cloud: its own subscription, network, encryption key and data store. This tool audits a fleet of those environments ("stamps") on Azure, stamps out a new customer that passes the same audit, and drills a regional failover against the recovery targets. An AI writes the evidence text a security reviewer asks for, and code checks every number in it.

**Live:** https://azure-customer-stamp-auditor.demo.tanglement.ai · Customers, subscription ids and figures are fictional; nothing is deployed to Azure.

## Try this (about 3 minutes)

1. Press **1. Audit the five-customer fleet**. Four of the five customers have planted problems, one is clean. High findings include: two customers sharing one encryption key, a data store open to the public network, a permanent subscription Owner, a replication lag of 45 minutes against a 15-minute target.
2. Press **2. Explain the shared-key finding**. Pick who it is written for (security reviewer, architect, on-call team). The page says which model answered; if the model's reply contains a number that is not in the facts, it is replaced by the plain text.
3. Press **3. Stamp a new customer**. The next free address block, a new subscription, key vault and data store are chosen, a Terraform module call is generated, and the whole fleet is audited again: the new stamp has no findings. Press "Add to the fleet" and the audit now covers six stamps.
4. Press **4. Drill a failover**. For one customer the recovery steps add up to 190 minutes against a 120-minute target. The drill lists each step with elapsed time and picks the manual steps to automate, and says honestly that automating them still leaves 135 minutes.
5. Press **5. Eval** to see recall per rule on generated stamps with one injected fault each, plus near-miss stamps that must stay quiet.

You can also edit the fleet JSON and audit your own changes.

## Why it is built this way

- **The code decides, the model words it.** Every finding, address block and minute count comes from tested rules. The model only writes the sentence for the reader you picked.
- **One stamp definition feeds everything.** The audit, the new-customer stamp and the drill read the same fields, so they cannot disagree.
- **Isolation is checked across customers, not just inside one.** A shared key, a shared subscription, a shared data store or an overlapping address block is only visible when you look at the fleet together.
- **No long-lived credentials.** Pipelines are expected to use a federated workload identity; a client secret, or one older than 90 days, is flagged.

## Run locally

```bash
cd projects/azure-customer-stamp-auditor
./run.sh setup && ./run.sh serve   # http://127.0.0.1:8032
./run.sh test
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no database, nothing stored on the server. Container: `Dockerfile`, serves on `$PORT`, `GET /health`.
- `fleet.py`: the stamp model (subscription, region and paired region, address block, key vault and key, data store, replication, recovery targets, pipeline auth, runner, approval and scan gates, role assignments, SIEM forwarding, failover steps) and the sample fleet.
- `checks.py`: 21 rules. Per stamp: client-secret pipeline (P1), secret age over 90 days (P2), shared runner (P3), missing approval or scan (P4), standing subscription Owner (A1), standing privileged role on a person (A2), no break-glass (A3), public data store (N1), platform-managed key (K1), no purge protection (K2), no zone redundancy (D1), no or unpaired recovery region (D2, D3), lag over RPO (D4), plan over RTO (D5), failover test older than 180 days (D6), logs not in the SIEM (O1). Across the fleet: shared subscription (I1), overlapping address blocks (I2, `ipaddress`), shared key (I3), shared data store (I4). Each finding has the evidence values, the fix as a Terraform or Azure setting, and the control family it supports.
- `onboard.py`: first free /22 inside 10.20.0.0/16, next subscription number, a stamp that satisfies every rule, rendered as a module call; the fleet is re-audited with the new stamp before the result is returned.
- `drill.py`: elapsed time per step, RTO as the sum, RPO as replication lag; greedy choice of the manual steps with the largest saving until the target fits or nothing is left.
- `explain.py`, `llm.py`: client for the shared free gateway (`LLM_GATEWAY_URL`); fallback and offline tiers are labelled; every figure of two or more digits in a reply must occur in the facts.
- `evaluate.py`: 13 injected faults x 6 stamps, 18 clean stamps and 5 near-misses (lag exactly at the target, a test exactly 180 days old, a 400-day-old secret that is not used, a plan exactly at the RTO); gate is recall of at least 0.95 and no extra rule firing. The generator was written alongside the rules, so this is a regression guard, not a benchmark.
- Limits: a fleet description is read statically; nothing is created in Azure, no real failover happens, step durations are inputs. Control names are families to cite, not a compliance claim.
