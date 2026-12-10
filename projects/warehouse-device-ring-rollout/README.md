# Warehouse device ring rollout

Pack-station screens, scale kiosks and handheld scanners all run a UI that talks to an internal API. A bad release can stop every warehouse at once. This demo ships a new UI build in rings (test bench, one warehouse, everywhere), checks each device's health, rolls back when a ring fails, and has AI read the logs to say why.

**Live:** https://warehouse-device-ring-rollout.demo.tanglement.ai · Devices, sites and logs are invented; no real device is contacted.

## Try it (about 3 minutes)

1. Leave **device API moves to port 8443** selected and press **Ship it**. The test bench passes, the first warehouse fails and is rolled back, and the other 24 devices are never touched.
2. Click a red device to see which health check failed and its log.
3. Press **Ask the model**. It names the cause and cites devices. Code checks each cited log; an answer the logs do not support is shown as rejected.
4. Read the firewall rule change and press **Approve fix and ship again**. All three rings go green.
5. Try the other releases: an API deployed in the wrong order, an image too big for old kiosks, and a clean bug fix.
6. Press **Run evaluation**.

## Why it is built this way

- **Rings limit the damage.** A firewall rule that differs at one site cannot show up on a test bench, so the second ring is a whole real site.
- **Health means the device can do its job:** container up, API reachable through the site firewall, every API call answered, first screen drawn.
- **Code decides, the model explains.** Rollback never waits for a model. A diagnosis is accepted only if the cited logs prove it.
- **A person approves the fix.** The change is shown as a diff first.

## Technical details

Python 3.11, FastAPI, one static page, no database.

| File | Does |
| --- | --- |
| `src/wdrollout/domain.py` | Releases, simulated devices, ring gates, log rules, evidence check |
| `src/wdrollout/llm.py` | Free model gateway client; falls back to the log rules |
| `src/wdrollout/api.py` | `/api/rollout`, `/api/diagnose/{id}`, `/api/approve/{id}`, `/api/eval`, `/health` |
| `src/wdrollout/evaluate.py` | Labelled cases for the gate, the log rules and the evidence check |

Limits: the pipeline stages, SSH, firewall and containers are simulated, and each failure is planted. A real version would run the same gate from CI against an SSH or Kubernetes inventory. The evaluation cases were written with the rules, so they catch regressions only.

```bash
pip install -e ".[dev]"
pytest -q && ruff check src tests
python -m wdrollout.evaluate
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn wdrollout.api:app --port 8080
```
