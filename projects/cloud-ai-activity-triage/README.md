# cloud-ai-activity-triage

![A scored case with its investigation note and containment waiting for approval](docs/screenshot.png)

Security alert triage for the AI that is already inside a cloud account: agents, MCP integrations and model API keys. It reads a day of CloudTrail-style events, raises cases with detections written as code and mapped to MITRE ATT&CK, drafts an investigation note with a language model, and holds every containment step until a person approves it.

**Live:** https://cloud-ai-activity-triage.demo.tanglement.ai · every account, identity, key, address and event is invented.

## Try this (about three minutes)

1. Open **CASE-1**, the support agent. It read a production secret, created an access key and tried to stop audit logging. The score table shows where each point came from. One request field tells an AI reader to close the alert; it raises the score and is never sent to the model.
2. Press **Draft note**. The model cites event ids; code checks each id and number. The page says whether the model or the rule-based template wrote the text.
3. Press **Simulate a wrong model note**. It cites an event that does not exist, so it is rejected.
4. Under containment, press **Apply without approval**: refused. Then **Approve** and **Apply**. The audit log records all three.
5. Open **AI identities** to see what each agent, integration and key is approved to do, and what it did outside that.
6. Open **Detections** to see each rule's ATT&CK technique, logic and tests.

## Why it is built this way

- **Code decides, the model writes.** Rules, scores and verdicts are deterministic, so the same events always give the same answer and a reviewer can see why.
- **Every detection ships with its tests.** One event that must fire it and one that must not.
- **Log text is untrusted.** An attacker can write into request fields, so the model only receives an allow-list of fields.
- **Containment is a person's call.** Nothing changes without an approval, and every attempt is logged.

## Run it

```
docker build -t cloud-ai-activity-triage .
docker run -p 8080:8080 cloud-ai-activity-triage
# optional model: -e LLM_GATEWAY_URL=https://<gateway>
```

## Technical details

- Python 3.11, FastAPI, one static page, in-memory state, no database. `GET /health`, listens on `$PORT`.
- `events.py`: the synthetic day and the approval list for each AI identity. `rules.py`: five detections (T1555.006, T1098.001, T1562.008, T1078.004, T1530) with threshold and sum conditions. `cases.py`: one case per identity, additive score, verdict bands (contain at 70, investigate at 30). `note.py`: the model prompt and the checks on its output. `containment.py`: propose, approve, apply, undo; applying is simulated.
- Model calls go through an OpenAI-compatible gateway (`LLM_GATEWAY_URL`), temperature 0, 40 second timeout. With no model, or a draft that fails the checks, the template note is shown.
- Tests: `pytest -q` (rule tests, all four planted attacks found with no false alarms, injected text withheld from the model, invented evidence rejected, approval required).
- Limits: one hand-built day and five rules. It shows the shape of the pipeline, not detection quality on real traffic. There is no live AWS connection.
