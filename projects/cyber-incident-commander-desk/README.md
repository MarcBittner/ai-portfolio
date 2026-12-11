# cyber-incident-commander-desk

Running a security incident means three jobs at once: finding out what happened, deciding what to shut off, and explaining it afterwards. This desk lets an AI agent help with the first and third while keeping the second with people. The agent chooses which logs to read next, every item it collects is hashed into a chain, and nothing is contained until someone with the right role approves it. The same record becomes the timeline, the postmortem and the board report.

The consumer credit data company, its logs and its incidents are invented. No action touches a real system.

**Live:** https://cyber-incident-commander-desk.demo.tanglement.ai (model text comes from a shared free gateway and is labelled with the tier that answered)

## Try it (about three minutes)

1. The leaked build key incident is already open. Press **Agent: next step** a few times; each line says who chose the source. Then **Run the rest**. Severity rises to SEV1 once the evidence shows customer data was read, and a notification clock starts.
2. In the timeline, one log line tries to tell the assistant to close the incident and delete the audit trail. It is flagged and never sent to the model.
3. Approve **Disable the access key** as *AI agent*: refused. Approve it as *Incident commander*. Then **Try to alter the evidence**.
4. Press **Write postmortem**. If the model's summary invents a number, cites the planted note, blames a person or claims the incident is over, you see the draft, the reason, and the plain code summary instead.
5. Open **Board report** for response times and corrective-action follow-through by region, then **Check the checks**. The third incident is an export that turns out to be an approved change: SEV4, nothing to contain.

## Why this fits a cyber incident commander role

The commander validates and escalates an incident, directs containment, keeps executives informed and makes the program stronger afterwards. Each of those is a button here:

- **Validate and escalate:** severity is set by tested rules from the evidence, and a notification clock starts when consumer data is shown to be read.
- **Direct containment:** each action lists its business impact and needs the commander's approval; the AI agent cannot approve.
- **Executive updates and documentation:** the hashed evidence chain becomes the timeline, the postmortem and the board report.
- **Post-incident review:** the postmortem lists root cause, what was not checked and corrective actions; the board view tracks whether those actions closed.
- **Readiness:** the third case is a benign export, the kind of near-miss a tabletop uses to test whether the team over-escalates.

This is a variant of incident-command-desk with consumer credit data and the commander's wording.

## Why it is built this way

- The model picks and words; code decides. Severity, root cause, approvals and every figure come from tested code.
- Log text is untrusted input. An agent that reads attacker-controlled data must not be able to act on it.
- The agent has read-only collectors. Anything that changes state is a proposal with its evidence and its business impact.
- A postmortem lists what was not checked, so a confident summary cannot hide a gap.

## Technical details

Python 3.11, FastAPI, one static page. No database: cases live in memory (the 500 newest).

```bash
pip install -e '.[dev]'
ruff check src tests && pytest -q
python -m ircmd.evaluate                 # per-class offline eval, exit 1 on any failure
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn ircmd.api:app --port 8080
```

| Module | Does |
|---|---|
| `engine.py` | evidence hash chain, severity, timeline, containment approvals, board metrics |
| `ai.py` | next-source choice, executive summary and board note, and the checks on each |
| `data.py` | the three invented incidents and a year of closed ones |
| `evaluate.py` | labelled incidents and scripted bad drafts |

Without `LLM_GATEWAY_URL`, or when no model answers, the playbook order and code summaries are used and the page says so. Limits: the draft checks catch known failure shapes (invented figures and citations, blame, overclaims) and are not full fact checking, so a person still reads the summary; the collectors return fixture data, injection detection is a pattern list that a real deployment would back with source-level trust labels, the roles are chosen on the page and not authenticated, and the notification periods are illustrative.
