# healthcare-agent-engagement-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://healthcare-agent-engagement-desk-demo.tanglement.dev

![refill queue with one stuck refill diagnosed](docs/screenshot.png)

For an engineer putting an AI agent into a health system. One invented client has one problem: specialty drug refills that miss their ship date because the reason is spread across four systems. The desk finds the reason, asks a named person to approve each fix, and carries the project from first demo to the weeks after launch. All patients and records are invented.

## Try it
1. In the refill queue, press **Investigate** on the first patient. You see each call to the four systems, identifiers masked, and the cause: authorization expired.
2. Type a name in **Approver name**, then press **Try approving as the wrong role**: refused. Press **Approve as prior-auth pharmacist**: the action runs and is logged.
3. Press **Confirm inventory**, then **Use recommended options for open decisions**, then **Run contract checks**. The design review reads DESIGN READY and 4 of 4 checks pass.
4. Tick the boxes under **Implementation and go-live readiness**. The status reads NOT READY until the four blocking controls are confirmed.
5. Under **Lead the client session**, press **C-suite steering committee**. A meeting brief is written from what you just did.

## Why it is built this way
- The agent's tools only read. Each of the five writes names a role and runs only after a named person in that role approves.
- The cause is worked out from what the four systems return, not looked up by patient.
- Identifiers, phone numbers and addresses are masked at one boundary, before any log, page or brief sees them.
- The server, not the browser, decides whether each project gate has passed.

## Technical details
- Python 3.11, FastAPI, one static page, no database. Each browser session is held in memory.
- `agent.py` has the tools, masking and diagnosis rules; `design.py` the design decisions and contract checks; `engagement.py` the gates; `audit.py` the hash-chained log.
- The agent is rule-based. No language model is called.
- The four systems are invented records shaped like FHIR R4, X12, NCPDP SCRIPT and REST interfaces. Minutes saved is a planning figure, not a measurement.
- Tests: pytest covers each patient's cause, masking, approval roles, the go-live gate, the audit chain and the brief.
- Not included: real system connections, sign-in.

```sh
docker build -t healthcare-agent-engagement-desk . && docker run -p 8080:8080 healthcare-agent-engagement-desk
```
