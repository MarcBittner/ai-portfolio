# Property marketplace vulnerability desk

![Vulnerability queue ranked by impact, with deadlines](docs/screenshot.png)

A commercial property marketplace holds confidential deal documents, and findings about it arrive from code scans, web app scans, AWS, identity and the office network. This page puts them in one queue ranked by what can really be exploited, gives each an owner and a deadline, escalates late ones, and turns the same record into SOC 2 and ISO 27001 evidence.

**Live:** https://property-marketplace-vuln-desk.demo.tanglement.ai · all data is invented and nothing touches a real system.

## Try it (about three minutes)

1. Look at the queue. A login bypass under attack is first. A 9.8 "critical" that the code never loads is far down.
2. Click the top row to see what the SIEM saw and which controls it touches, then **Write escalation message**. A model writes it; code checks it. **Show a bad draft being caught** shows a made-up number and a false all-clear being refused.
3. Press **Jump ahead 7 days**. Warnings become missed deadlines, urgent ones go to the Head of Security and are recorded as audit exceptions.
4. Press **Owner says fixed**: the finding stays open. Press **Rescan confirms**: it closes.
5. Press **Build audit evidence**: every finding by control, with its status and the proof on file.
6. In **Researcher report intake**, send a sample report. Try "Report that tries to steer the AI": the text asks to be marked harmless and is not.

## Why this fits a senior security engineer role

- **Vulnerability management that gets findings closed:** ranking, owners, deadlines, escalation.
- **SAST, DAST, AWS and IAM in one view,** with what the SIEM saw next to the finding.
- **Audit readiness:** evidence is a by-product of the daily work, not a spreadsheet built the week before.

## Why it is built this way

- **Exploitability before severity.** Whether attackers are using a flaw, whether our code reaches it and whether it faces the internet matter more than its generic score.
- **Closed means verified.** An owner's word does not close a finding; a rescan does.
- **The model reads and writes, code decides.** Priority, deadline, owner, escalation and evidence status are plain rules. A model draft with an unknown number or a false all-clear is not shown.
- **A report cannot talk its way down.** For an incoming report, the more serious of the model reading and the rule reading wins.

## Run it

```bash
pip install -e ".[dev]"
uvicorn propvuln.api:app --app-dir src --port 8080
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page. No database; the page sends the simulated day and closed ids with each request.
- Score (`src/propvuln/engine.py`): exploitation (active 40, public 25), reachable 20, internet-facing 15, data at stake up to 20, half the CVSS score. Exploitation counts a quarter if the code is not reachable. P1 from 75, P2 from 55, P3 from 30. Deadlines 3, 14, 45 and 90 days.
- Control mapping is by finding source (`CONTROLS` in `data.py`); a real program would map each finding and have the auditor agree the mapping.
- API: `GET /health`, `GET /api/queue`, `GET /api/evidence`, `POST /api/note/{id}`, `POST /api/intake`.
- Model access goes through the shared llm-gateway (`LLM_GATEWAY_URL`), temperature 0. The page names the tier that answered; with no model, templates and keyword rules do the work and the page says so.
- The weights are a stated starting point, not tuned against real incident data. The scanner feeds, SIEM notes, rescan and ticket routing are simulated.
