# Escalation bench: Microsoft 365 and Azure

A service desk ticket comes up to an escalation engineer. Open the evidence, test a cause, choose a fix, and get the change plan, the client update and the knowledge article.

**Live:** https://m365-escalation-bench.demo.tanglement.ai (press **Start the guided tour**)

All data is made up. Nothing connects to a Microsoft tenant; the log lines are written by hand in the shape of the real ones.

## What it does

- Five escalations: Conditional Access and Intune compliance, Exchange mail flow (SPF), Entra Connect password hash sync, AD FS token signing certificate, Purview data loss prevention.
- The queue puts missed response targets first, then priority.
- A cause is confirmed only when the evidence that proves it has been opened. A wrong cause is ruled out only by the evidence against it.
- A fix is refused until the cause is confirmed. Shortcuts that weaken security are refused with the reason.
- The write-up has owner, window, steps, test and rollback.

## Run it

```bash
pip install -e ".[dev]"
pytest
uvicorn escbench.app:app --port 8080
```

Python 3.11 and FastAPI, one HTML page, fixed rules, no AI model. The server keeps no state.

## Not included

Sign-in, any call to Microsoft Graph or PowerShell, ticketing system integration.
