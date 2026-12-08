# network-change-and-maintenance-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A planner for the routine work on a large Ethernet fabric that carries GPU traffic: replace a transceiver, upgrade a switch, swap a chassis, add a leaf. You give it a change request. It works out which links go dark, how hot the remaining uplinks run, which tenants feel it, and whether the change fits the window those tenants can tolerate. Then it says APPROVE, APPROVE WITH CONDITIONS or REJECT, writes the per-vendor commands, an Ansible playbook and a Git change set, and proves the rollback restores the starting state. A second tab is the on-call side: an agent reads mixed-vendor logs, optics and counters, tests six possible causes and cites its evidence. A language model explains and offers a second opinion; code makes every decision.

**Live:** https://network-change-and-maintenance-planner.demo.tanglement.ai. The fabric, tenants and incidents are invented.

## Try it in three minutes

1. The page opens on **CR-102**, a spine upgrade proposed for 14:00 UTC. Press **Assess**. It is rejected: with one spine out, the serving tenant's busiest leaf runs at 83% of its uplink, and that tenant only tolerates that in its 03:00-07:00 quiet window.
2. Press **Use suggested window**. The same change at 03:00 becomes APPROVE WITH CONDITIONS, and the conditions say what to watch.
3. Pick **CR-104** (two spines at once): rejected because a leaf would need more than its uplinks can carry. The page shows the rolling alternative, one device at a time, which passes.
4. Pick **CR-103** and press **Plan**. You get the Git branch and files, four gates run by the app (blast radius, rollback round trip, every mutation has an inverse, window fit), the commands in each vendor's syntax, the playbook and the rollback.
5. Open **On-call triage**, pick the first starred case and press **Investigate**. Each step and each hypothesis lists evidence chips; click one to see the raw log line, reading or calendar entry behind it. **Propose action**, then **Approve**: the action waits for a person, and the **Approvals** tab shows the audit trail.
6. Open the starred *expected_maintenance* case: the flaps are explained by a running change and the agent proposes nothing.
7. Press **Model second opinion**: the model picks a cause from a closed list, the page shows whether it agrees with the tested hypotheses and which model answered. **Eval** shows all numbers offline.

## Why it is built this way

- Code decides, the model narrates. Capacity, tenant impact, windows, verdicts and causes come from small tested functions. The model's blast-radius brief is shown only if every number in it appears in the computed facts; its cause pick must be one of the closed list, and the page says when it disagrees.
- A plan is never trusted. The commands, playbook and rollback are rendered from one list of state operations, and the rollback is checked by applying forward then back to a state model and comparing with the start.
- A REJECT comes with a way forward: the next safe window, or a rolling alternative checked step by step.
- Risky actions are proposed, approved by a person and logged. A change the planner rejects cannot be approved from the triage tab.
- Every conclusion cites evidence that resolves to a log line, a reading, a calendar entry or a fabric record.
- The demo works with no model at all. The tests and the eval never call one.

## Run it

```
pip install -e ".[dev]"
PYTHONPATH=src uvicorn netchange.api:app --port 8080
pytest -q && ruff check src tests
PYTHONPATH=src python -m netchange.evaluate        # add --write to refresh eval-report.md
```

Set `LLM_GATEWAY_URL` to turn the model on; leave it unset for the deterministic path.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database. State (the approval queue and audit log) is in memory and cleared on restart. Container: non-root, listens on `$PORT`, `GET /health`, 192 MB.
- **Fabric model** (`fabric.py`): 4 spines and 8 leaves (6 GPU, 2 border) in a Clos, one 400G link from every leaf to every spine, four vendors and NOS families (EOS, Junos, NX-OS, SONiC), dual-homed leaf pairs, five tenants each with a quiet window, a spine port budget.
- **Change assessment** (`change.py`): drains or link losses are applied to the model; each leaf's demand (plus a failed pair's demand) is divided by its remaining uplinks. Above 75% is "tight", above 100% "congested", no uplink or an unpaired leaf drained is "down". Congested rejects; tight or down must sit inside the tenant's quiet window (reject with the next window otherwise, condition if inside); scale-out checks free ports on every spine. Multi-device changes that fail get a rolling re-check with consecutive windows.
- **Plan** (`plan.py`): operations with old and new values and a phase (drain, change, restore). Vendor renderers cover drain by route-map, interface shutdown, image install and neighbor add for the four NOS families; the playbook uses each vendor's collection module, `serial: 1`, and pre and post checks. Rollback is the inverse of the drain and change phases in reverse order.
- **Triage** (`triage.py`): a parser for four syslog formats feeds six hypothesis tests (low transmit power plus rising CRC, low received power with healthy transmitters, saturation with drops and no CRC, oversized frames after a recent change, flaps inside an active change window, a sub-threshold blip). Exactly one must be supported or the result is "unknown: escalate". Thresholds are synthetic.
- **Model use** (`llm.py`): all calls go through a shared gateway chain (cached, hosted free models, small CPU model, offline text). The page labels the tier that answered. Brief: output rejected if it contains a number not in the facts. Opinion: the prompt carries plain-language findings computed by code; the reply must name a cause id.
- **Eval** (`evaluate.py`): 12 seeded incidents (6 causes, 2 variants each), 10 labelled change requests with verdicts, rollback round trip for every plan, evidence resolution, and two closed-loop checks (the suggested window turns CR-102 into a pass; the rolling alternative for CR-104 passes). `eval-report.md` is the committed output; the gate fails the process on any miss.
- **Limits:** the fabric and demand are static and invented; no device is contacted; the plans are rendered, not executed; the vendor commands follow each NOS's usual syntax but were not run on hardware.
