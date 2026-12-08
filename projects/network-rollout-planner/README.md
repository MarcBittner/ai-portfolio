# network-rollout-planner

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![plan screen](docs/screenshot.png)

A planner for rolling a private mesh network out at a new customer. It reads a customer's call notes and access requirements, writes the access policy and the subnet-router setup, and then proves the plan by simulating who can reach what. A plan is only marked ready when every simulated check passes. For a customer whose setup already does not work, it finds the cause, applies a fix and re-runs the checks. A language model explains the results in plain words; it never decides whether something is allowed.

**Live:** https://network-rollout-planner.demo.tanglement.ai. The three customers, their networks and their notes are invented.

## Try it in three minutes

1. The page opens on the first customer: an AWS network with an orders database, a staging API and two web servers. Read the call notes, then press **Analyze**. The requirements become a table, each tied to the note it came from, with a list of open risks that each name their source.
2. Press **Explain** under "What changes for whom". The model writes one or two sentences; the label under it says which model answered. If it states a number the computation did not produce, the page shows a plain template instead and says so.
3. Press **Generate plan**. You get the access policy, the commands for two subnet routers (including the cloud-side switch each cloud needs) and a table of simulated checks. The contractors group is allowed to reach the staging API and is shown to be blocked from the database. The badge reads READY only because every check passed.
4. Open **Broken setup** and choose the third customer, press **Diagnose and fix**. Nothing works from the laptops. The first pass finds a route that was advertised but never approved, a port typed wrong (5671 instead of 5672) and a wildcard rule left over from a migration. After the fix is applied, a second problem that was hidden behind the first shows up: two networks share address space and traffic goes to the wrong site. The page shows each round, the corrected policy and the feedback this case would give the product team.
5. Open **Eval**: every kind of fault injected into every customer's plan, the cause found, and whether the fix verified, all offline.
6. **Reusable assets** lists the patterns each rollout used and the snippet that carries to the next customer. **Probe** answers one question at a time: can this laptop reach that host on that port?
7. On the first tab, **Extract requirements with AI** asks the model which requirement line each call note states. The result table shows whether the model's pick matches the reviewed mapping; only reviewed lines are used.

## Why it is built this way

- Code decides, the model narrates. Access, routing and verdicts come from a small tested simulator. The model explains and proposes, and every model output goes through a check before it is shown.
- A plan is never "ready" on trust. Every requirement turns into simulated checks, and a "must not reach" requirement is tested as hard as a "must reach" one.
- A one-off becomes a repeatable asset. Each rollout is recorded as a set of named patterns with parameterised snippets, so the second customer starts from the first one's work.
- Least privilege by default. Routers advertise only the /24 ranges that hold a required host, and external groups get one host and one port.
- Every risk, requirement and cause points at where it came from: a note, a requirement, a rule or a router.
- The demo works with no model at all. Tests and the eval never call one.

## Run it

```bash
cd projects/network-rollout-planner
pip install -e ".[dev]"
uvicorn rollout.api:app --port 8040      # open http://127.0.0.1:8040
pytest -q
python -m rollout.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model explanations and note mapping.

## Technical details

- **Policy model** (`netmodel.py`). A mesh-style access policy: groups, tag owners, host aliases, ordered `accept` rules with `src` and `dst:ports`, and `autoApprovers.routes`. Default deny. Sources match `*`, groups, tags, users, `autogroup:member` and addresses; destinations match devices (by tag, group or user) and addresses. Port lists and ranges are supported. `check_refs` reports any tag, group, host or port list that is used but not defined.
- **Routes.** A router's advertised route is effective if it was approved by hand or if an auto-approver covers it for one of the router's tags. For an address behind a router, the longest effective prefix wins. The result is `ok`, `unapproved`, `unadvertised`, `misrouted` (the winner belongs to another network) or `ambiguous` (equal prefixes in two networks).
- **Requirements** (`reqs.py`). Lines of `allow|deny <group|tag> -> <host|tag>:<ports> [note]`. Each becomes probes: up to two source devices, up to two destination devices, one probe per port. A selector that matches no device becomes a failing probe, not a silent skip. A `deny` probe passes only if no rule accepts the flow.
- **Generation** (`planner.py`). Rules are merged per source, routes are the /24 of each required host, routers of one network get identical routes, auto-approvers cover them, and each router gets forwarding, `meshctl up` and the cloud-side steps for AWS (source/destination check), GCP (IP forwarding), Azure (NIC forwarding) or an on-premises static route. Eight named patterns are recorded per rollout.
- **Diagnosis** (`diagnose.py`). Failing probes map to eight causes: `POLICY-UNDEFINED-REF`, `ROUTE-NOT-APPROVED`, `ROUTE-NOT-ADVERTISED`, `ROUTE-OVERLAP`, `ACL-PORT-MISSING`, `ACL-NO-RULE`, `TAG-MISSING`, `OVER-BROAD`. Each has a fix function. `repair` applies the fixes of one round, re-runs every probe, and repeats up to six rounds. It reports `verified` only if everything passes and nothing that passed before now fails.
- **Model paths** (`llm.py`). Narration: one call per explanation to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 70; the reply is shown only if every number in it appears in the facts, otherwise the template is shown with the reason. Mapping: one call per note, `max_tokens` 4, as a multiple choice over the requirement lines (a small CPU model cannot reliably write a line, but it can pick one); the number must be in range and is compared with the reviewed mapping, and a wrong pick is shown as such, never used. The tier and label come from the gateway and are shown; on a gateway error, an offline tier or a rejected reply the deterministic text is used.
- **Eval** (`evaluate.py`, report in `eval-report.md`). Generated plans for the three customers must validate and produce no diagnosis. Then eight fault kinds are injected into each generated plan by code that shares nothing with the diagnoser, plus the as-found broken setup. Scored per cause (precision and recall, floor 0.9), exact cause set, and fix verification. The tests break a diagnosis and a fix on purpose to prove the gate fails.
- **Service.** FastAPI, stateless (everything is recomputed from the request), bodies capped at 60 KB, requirement lines at 40, the page renders all text with `textContent`. One container, 192 MB, read-only filesystem, no database.
- **Limits.** It models access rules and routes, not the data path: no relay or NAT traversal, no exit nodes, no SSH-access rules, no IPv6, no 4via. Policies use the classic `acls` form, not `grants`. Python was chosen because the model path and the tests live there; the evaluator is small enough to port.
