# soc-investigation-agent

![An investigated signal with verdict, scope and evidence](docs/screenshot.png)

An agent that takes a security signal and investigates it end to end. It gathers telemetry with tools, rebuilds the timeline, says which machines and accounts are affected, and gives a verdict where every claim points at an event. When the evidence does not settle it, an analyst gets the case already assembled.

**Live:** https://soc-investigation-agent.demo.tanglement.ai · every customer, user, machine and event is invented.

## Try this (about three minutes)

1. Open **SIG-101**, encoded PowerShell. The vendor rated it low. The agent follows the file hash to a second machine and proposes isolating both. Click an evidence id to jump to the event.
2. Open **SIG-102**, a process reading password memory. A command line contains a note telling the AI to close the case. It is highlighted and counts as evidence of an attack.
3. Open **SIG-104**, a signed Microsoft tool doing the same. The evidence does not settle it, so it goes to an analyst with the open questions written out.
4. In any case, press **Try to read another customer's data**. The tool layer refuses.
5. Press **Simulate a wrong model**, then **Simulate model outage**. Invented evidence is rejected; with no model the investigation still completes.
6. Tab 2: what the agent may do on its own, per kind of signal. Mailbox rules are not yet allowed to act alone because there are too few measured cases.
7. Tab 3: try four changes. Adding a VPN lookup ships. Trusting vendor severity, following notes in telemetry and dropping the fleet search are blocked, with the reason.

## Why it is built this way

- **Code decides, the model words it.** Collection, scoring, verdict and actions are plain tested code. The model writes the summary, and it is shown only if every citation exists and it agrees with the verdict.
- **Telemetry is attacker-controlled.** Nothing read from an event is treated as an instruction.
- **Tenant isolation sits in the tool layer**, not in a prompt.
- **Autonomy is earned.** A kind of signal may be closed or acted on automatically only after enough measured decisions with none wrong.
- **A change must prove itself** on labelled cases before it replaces what is running.

## Limits

The labelled cases come from a generator in this project, so zero errors shows that the gate and the autonomy rule work, not how this would score on real telemetry. The investigation plan is fixed per kind of signal; the model does not choose tools. State is in memory and actions are simulated.

## Technical details

Python 3.11, FastAPI, one static page.

| File | What it does |
|---|---|
| `src/socagent/tools.py` | Tenant-bound data access, every call recorded |
| `src/socagent/agent.py` | Collection plan, cited findings, verdict, action, hash-chained audit |
| `src/socagent/narrate.py` | Model summary and the citation check |
| `src/socagent/evaluate.py` | Labelled-case scoring, autonomy rule, change gate |
| `src/socagent/world.py` | Synthetic telemetry and answer key |

```
docker build -t soc-investigation-agent .
docker run -p 8080:8080 -e PORT=8080 soc-investigation-agent
pip install -e ".[dev]" && pytest -q && ruff check src tests
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to get model summaries.
