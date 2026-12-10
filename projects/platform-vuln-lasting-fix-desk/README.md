# platform-vuln-lasting-fix-desk

![Security findings, fixed so they do not page twice](docs/screenshot.png)

A platform that hosts other companies' regulated apps gets findings from image scans, cloud config scans, dependency scans, penetration tests and on-call pages. Two questions matter for each one: how soon, and will this fix last. This page ranks every finding by whether it is exploited and reachable, then decides between a one-off patch and a new secure default (base image, Terraform module, CloudFormation template, Ansible role or shared library) with a check that stops it coming back. Each fix lists the evidence an audit will ask for.

A model proposes the priority and the kind of fix. Code recomputes both and rejects a wrong proposal.

**Live:** https://platform-vuln-lasting-fix-desk.demo.tanglement.ai · all data is generated and fictional; approving simulates the tickets.

## Try this (about three minutes)

1. **This week's findings.** Press "Run it". The exploited TLS flaw is P1 and is fixed in the base image 140 apps inherit. The open database port has happened twice before, so it becomes a Terraform module default with a policy check. The critical flaw in a build-only tool is only P3.
2. **Bad proposals.** Press "Closes the open port by hand, for the third time". It is rejected: a repeat finding needs a lasting fix.
3. **Paged for the same thing again.** A medium-severity finding still gets a new default, because it keeps coming back.
4. **Exploited, and no patch yet.** The plan restricts access first, opens an incident and says to tell affected customers.
5. **Nothing urgent and nothing repeating.** The page declines to open any work.

Press "Ask the model first" to see a small free model's proposal go through the same checks. The page says which model answered.

## Why it is built this way

- A score ranks flaws in general. Exploitation and reachability rank them for this platform.
- A patch removes one instance. A default plus a check removes the class, so the same page does not arrive twice.
- Evidence recorded when the ticket closes is cheaper than evidence rebuilt before a recertification deadline.

## Run it locally

```bash
cd projects/platform-vuln-lasting-fix-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page. State is in memory; one container, 256 MB.
- **Priority:** P1 (2 days) exploited and reachable; P2 (14) reachable and CVSS 7 or higher; P3 (60) reachable, or CVSS 9 or higher; otherwise P4 (180).
- **Fix kind:** a platform default if the finding was seen before, or 20 or more customer apps are affected; otherwise a patch.
- **Verifier:** every finding triaged; priority and fix kind equal the recomputed values.
- **Model:** called through the shared LLM gateway (`LLM_GATEWAY_URL`). Without it, or if its answer fails a check, the code's answer is shown and labelled.
- **Scope:** findings are supplied; the demo does not run scanners or change any cloud account.
