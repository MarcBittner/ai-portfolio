# Vulnerability deadline desk

![Vulnerability queue ranked by exploitability, with deadlines](docs/screenshot.png)

A small security team gets findings from everywhere: cloud, container images, code dependencies, company laptops and the product's own connected device. This page puts them in one queue ranked by what can really be exploited, gives each an owner and a deadline, and escalates before and after the deadline is missed.

**Live:** https://vuln-sla-escalation-desk.demo.tanglement.ai · all data is invented and nothing touches a real system.

## Try it (about three minutes)

1. Look at the queue. A login bypass under attack is first. A 9.8 "critical" that the code never loads is far down.
2. Click the top row, then **Write escalation message**. A model writes it; code checks it. **Show a bad draft being caught** shows a made-up number and a false all-clear being refused.
3. Press **Jump ahead 7 days**. Warnings become missed deadlines, urgent ones go to the Head of Security and are recorded as audit exceptions.
4. Press **Owner says fixed**: the finding stays open. Press **Rescan confirms**: it closes and the numbers move.
5. In **Researcher report intake**, send a sample report. Try "Report that tries to steer the AI": the text asks to be marked harmless and is not.

## Why it is built this way

- **Exploitability before severity.** Whether attackers are using a flaw, whether our code reaches it and whether it faces the internet matter more than its generic score.
- **Warn before the breach.** The owner's lead hears at 60% of the deadline, while there is still time.
- **Closed means verified.** An owner's word does not close a finding; a rescan does.
- **The model reads and writes, code decides.** Priority, deadline, owner and escalation are plain rules. A model draft with an unknown number or a false all-clear is not shown.
- **A report cannot talk its way down.** For an incoming report, the more serious of the model reading and the rule reading wins.

## Run it

```bash
pip install -e ".[dev]"
uvicorn slaesc.api:app --app-dir src --port 8080
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page. No database; the page sends the simulated day and closed ids with each request.
- Score (`src/slaesc/engine.py`): exploitation (active 40, public 25), reachable 20, internet-facing 15, data at stake up to 20, half the CVSS score. Exploitation counts a quarter if the code is not reachable. P1 from 75, P2 from 55, P3 from 30. Deadlines 3, 14, 45 and 90 days.
- API: `GET /health`, `GET /api/queue`, `POST /api/note/{id}`, `POST /api/intake`.
- Model access goes through the shared llm-gateway (`LLM_GATEWAY_URL`), temperature 0. The page names the tier that answered; with no model, templates and keyword rules do the work and the page says so.
- The weights are a stated starting point, not tuned against real incident data. The scanner feeds, rescan and ticket routing are simulated.
