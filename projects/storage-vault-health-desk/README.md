# storage-vault-health-desk

A health scoreboard for an object-storage fleet that keeps each file as 20 shards on 20 different machines, any 17 of which can rebuild it. It answers the questions an on-call lead asks first: which vaults are close to losing data, whether the failures share a cause, what is safe to reboot today, and what to tell everyone.

Live: https://storage-vault-health-desk.demo.tanglement.ai. All data is synthetic.

![Vault scoreboard and alerts](docs/screenshot.png)

## Try it (about 3 minutes)

1. **Rack loses power.** One vault goes red: it had been expanded with too many shards in one rack.
2. **Draft the incident brief.** Code states the impact; a model writes the likely cause and next actions, citing alert ids. A corrective-action table for the review sits under it.
3. **Patch everything now.** Refused, with the vaults that would be left with no spare shard.
4. **Patch one safe wave.** Approve, apply, and see it in the audit log.
5. **Quiet week.** A few drives have failed, nothing pages, and no incident is declared.
6. **Show the eval.** Per-alert precision and recall, and the checks on the gate and the model.

## Why it is built this way

- **Code decides, the model writes.** Spare shards, alerts and the reboot gate are plain tested code. The model only words the cause and next actions.
- **The model is checked.** A draft that cites an alert that does not exist, states a number that is not in the evidence, or blames something the rules did not find, is discarded and the page says so. This check does not prove the wording is right, so a person reads it before it goes out.
- **Alerts name the shared cause.** Twenty down machines in one rack is one power event, not twenty tickets.
- **Maintenance cannot make things worse.** No reboot is approved if it would leave a vault without a spare shard.

## Technical details

Python 3.11, FastAPI, one static page. State is in memory, per browser session.

| File | What it does |
|---|---|
| `fleet.py` | 8 vaults x 20 pods x 60 drives across 20 racks, and the three scenarios |
| `detect.py` | spare shards per vault, alerts, read-availability budget, Prometheus text and alert rules |
| `plan.py` | reboot waves, at most 2 pods per vault, at least 1 spare shard during the reboot |
| `brief.py` | prompt, grounding validator, rules fallback, review draft |
| `evaluate.py` | injected faults and near misses, gate safety, validator cases |

Endpoints: `/health`, `/metrics` (Prometheus format, also readable by VictoriaMetrics), `/alert-rules.yml`, `/api/board`, `/api/incident`, `/api/plan`, `/api/approve`, `/api/apply`, `/api/eval`.

The model is reached through `LLM_GATEWAY_URL` (OpenAI-compatible). Without it, or on a rejected draft, the rules brief is shown and labelled.

```bash
pip install -e ".[dev]"
pytest -q
python -m vaulthealth.evaluate
PYTHONPATH=src uvicorn vaulthealth.api:app --port 8080
```

Limits: a stripe is modelled as one drive slot across a vault's 20 pods; rebuild time is not simulated; the eval is a regression gate on synthetic faults, not a measure of accuracy on a real fleet.
