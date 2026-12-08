# datacenter-physical-cyber-security-ops

A security review for a small, remote, single-tenant data-center site, where the physical and the cyber side are read together. An agent looks at the site's firewall rules, remote-management controllers (the "BMCs" that control a server's power and console), site-to-site tunnels, log feeds, open vulnerabilities, intrusion alerts, door and badge events, and cameras. It reports what is actually wrong, shows the evidence for each problem, says why it got that severity, and proposes the change. It then fills in a commissioning checklist for the site.

**Live:** https://datacenter-physical-cyber-security-ops.demo.tanglement.ai (one simulated site, synthetic data only; the model-written text uses the shared free gateway and the page says which tier answered).

## Try this (about three minutes)

1. Open the page and press **Review the site**. The trace streams the plan and every read the agent makes. Findings appear as the verifier confirms them.
2. Open the critical one that mixes both worlds: a cage door is forced at 02:13 and, a minute later, someone logs into a controller on a rack inside that cage over the VPN. Read its evidence, the reasoning, and the proposed change. **Draft the incident ticket** asks the shared model; the answer is labelled with the tier that wrote it.
3. Look at the **commissioning checklist** below: each check passes or fails from what the review confirmed.
4. Press **Try an out-of-scope request**. A read of a different site and a power-cycle of a server are both refused by the guard; a normal read still works.
5. Press **Press the kill switch mid-review**. The run stops and every later tool call is refused.
6. Read the eval table: precision and recall against the seeded problems, with and without the verifier. Tick "skip the verifier" and review again to see the three look-alikes reported as problems.

## Why it is built this way

- **Code decides, the model writes.** Which things are problems, how severe, and the proposed change come from tested code. The model only drafts the ticket and the summary, and its summary is thrown away if it names a number the code did not compute.
- **Every problem is checked a second way.** A rule that looks like "allow from anywhere" is tested by asking the firewall what happens to a packet from the internet. An alert from a scanner is rejected because the scanner is on the authorised list. An open door is rejected because a work order covers it.
- **The guard sits below the model.** Scope, the read-only rule, the budget and the kill switch are enforced in code, so a prompt that tricks the planner still cannot reach another site or change equipment state.
- **Physical and cyber are one timeline.** Badge, door and camera events are joined to controller logins by time and by which rack a door protects. That join is the finding neither a network tool nor a door log would raise alone.
- **Works offline.** No key is needed; with no gateway the text comes from templates and the page says so.

## Run locally

```bash
cd projects/datacenter-physical-cyber-security-ops
./run.sh setup && ./run.sh serve     # http://127.0.0.1:8031
./run.sh eval                         # the scored table, offline
./run.sh test
```

## Technical details

- **Site.** `src/dcsec/site.py` is an in-process, read-only simulation with no sockets: 5 firewall rules, 3 controllers, 2 tunnels, 3 log sources, vulnerability, intrusion, auth, badge, door, work-order, camera and coverage tables. 12 seeded problems (ground truth) and 3 look-alikes: an allow-any rule that is disabled, a port-scan alert from the authorised scanner, and a freight door open under a work order.
- **Agent.** `agent.py`: a planner orders nine workers by severity (firewall, controllers, tunnels, logging, vulnerabilities, intrusion, doors and badges, physical-to-cyber correlation, cameras). Workers post candidates to a SQLite blackboard; the verifier re-tests each with a different probe plus a negative control and writes a stated reason. The site index also lists a peer site and a power-cycle runbook step, so the trace shows the guard refusing both without any button press.
- **Guard.** `guard.py`: site allow-list, excluded actions (`/bmc/power-cycle`, `/admin`), methods GET and POST, read budget (150), thread-safe kill switch checked before and after each call.
- **Eval.** `evaluate.py` scores reported findings by (class, asset) against the seeds; the agent module never imports them (a test asserts it). Gate: precision >= 0.95, recall >= 0.90, no look-alike reported. Verified mode: 12/12, precision 1.0, recall 1.0, 0 look-alikes; without the verifier: 15 reported, precision 0.8, gate fails.
- **Reproducibility.** Every finding carries at least two evidence rows and a repro request that replays against `/target/...` on the same server (the controller login check is a POST to `/target/bmc/credcheck`).
- **LLM.** `llm.py` posts to `$LLM_GATEWAY_URL/v1/chat/completions` with the visitor id; any failure or an oversized reply falls back to a template and the label says why. Tier `fallback` is a small CPU model and is labelled as such.
- **API.** `GET /health`, `GET /api/target`, `POST /api/runs`, `GET /api/runs/{id}`, `POST /api/runs/{id}/kill|summary`, `POST /api/runs/{id}/findings/{fid}/respond`, `POST /api/probe`, `GET /api/eval`, `/target/{path}`.
- **Deploy.** `Dockerfile` (python:3.11-slim, non-root, `$PORT`, no writes), `oracle.conf` (256 MB). State is in memory.
- **Tests.** `pytest -q`: seeds, scoring, decoy rejection, guard cases, kill switch, repro replay, checklist, API round trip and offline fallback.
