# Legacy switch-off desk

A technology leader moving off old systems needs to know which one can be switched off, in what
order the dependent systems move, and what still blocks it. This small tool answers that, and
compares building a replacement with buying one.

**Live demo: [legacy-switch-off-desk.demo.tanglement.ai](https://legacy-switch-off-desk.demo.tanglement.ai)**

All systems, integrations, records and costs are made up.

![A refused and then cleared switch-off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/legacy-switch-off-desk/docs/main.webp)

## Try it

1. Press **Start the tour**, or press **Switch it off** to see the refusal and its blockers.
2. Publish the replacement API contract (version, owner, documentation).
3. Move each dependent system to the API and apply the data rules. Then switch it off.
4. **Build or buy** compares total cost per year. **Inventory** lists every integration.

## How it works

Python 3.11 and FastAPI. The rules are in `src/switchoff/plan.py`; the server keeps no state.
The API is described at `/docs`. A system can be switched off only when the replacement contract
is complete, every dependent system has moved and the trial conversion has no mismatch.
It does not connect to real systems, and the cost comparison covers money only.

```
pip install -e ".[dev]" && pytest -q
PYTHONPATH=src uvicorn switchoff.api:app --port 8080
```
