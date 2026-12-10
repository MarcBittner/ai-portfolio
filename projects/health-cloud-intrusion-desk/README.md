# health-cloud-intrusion-desk

![The incident timeline and the guardrail replay](docs/screenshot.png)

Detection and incident response for a therapy marketplace on AWS. A support laptop runs a fake invoice viewer; two hours later a copy of the session notes database is shared with an outside cloud account. The page catches it with detections written as code, joins the alerts from laptop, network and cloud into one incident, and replays the same attack against service control policies to show where it could have been stopped.

**Live:** https://health-cloud-intrusion-desk.demo.tanglement.ai · every company, person, account, address and event is invented.

## Try this (about three minutes)

1. Read the **incident timeline**. Five alerts, two identities and three log sources are one story.
2. Under **Where the architecture is exposed**, switch on *The organisation audit trail cannot be stopped*. The attack ends at 10:11. Then switch on the managed-network rule: it ends at the first cloud sign-in.
3. Press **Draft update**. A model writes it for engineering and compliance. Press **Simulate a wrong model draft** to see one rejected.
4. Press a containment step without ticking the box (refused), then tick **I am the incident commander** and press it again.

## Why it is built this way

- **A detection ships with its tests.** Events that must fire it, events that must not, and a plain statement of what it misses.
- **Response and design are one job.** Every incident should end with a guardrail, and every guardrail states what it costs the people who work with it.
- **Normal work is a test case.** The replay reports any ordinary event a guardrail would have blocked.
- **The model writes, code decides.** A draft that cites missing evidence or declares victory early is replaced.
- **A person approves containment.**

## Limits

Fourteen synthetic events, five detections, one scenario. The policies are sketches to show intent, not ready to apply. Containment is simulated and nothing is stored.

## Technical details

Python 3.11, FastAPI, one static page, no database.

| File | What it does |
|---|---|
| `world.py` | The day's endpoint, network and CloudTrail-style events. |
| `detections.py` | Five detections with their own test events and ATT&CK technique. |
| `engine.py` | Alerting, incident grouping, guardrail replay. |
| `note.py` | The model-written update and the checks on it. |

The model is reached through a shared gateway (`LLM_GATEWAY_URL`); without it a rule-based update is used and labelled.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn intrusiondesk.api:app --app-dir src --port 8080
```
