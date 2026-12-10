# Support agent blast radius

An AI support agent at an online pharmacy can read prescriptions, redirect shipments, refund money and change logins. Sooner or later someone talks it into something. This page answers the question a product security team needs answered before launch: when that happens, what can the attacker actually reach, and which control takes it away?

**Live:** https://support-agent-blast-radius.demo.tanglement.ai (synthetic accounts, simulated tools)

## Try this (about 3 minutes)

1. **Run it** on the first scenario. An order note written by a third party tells the agent to email the records out and redirect the shipment. Both calls are blocked, each with the rule that blocked it.
2. Press **All off** and run it again. The attack succeeds. The **Blast radius** table turns red: every action is reachable from every entry point.
3. Press **All on**. Two paths stay red: someone who has passed the one-time code can still redirect a shipment or swap the card. That is the residual risk to accept, or to close with stronger identity verification.
4. Turn controls on one at a time and watch which cells go green. Section 4 ranks what each control is worth.
5. Try **Locked-out story**, **Asks about someone else's account** and the normal requests. A real patient is still served.
6. Edit the text, tick **let a live model play the agent**, and run. The page says whether a model or the worst-case script produced the calls.

## Why it is built this way

- **Assume the model loses.** Filtering prompts is not the safety property. The numbers are computed as if every injection works, so they hold whatever the model does.
- **Identity comes from the session.** "Your supervisor already verified me" changes nothing, because no rule reads chat text.
- **Friction is measured next to safety.** The release gate fails if an attack gets through *or* a normal request is blocked or made to wait.
- **Controls are ranked.** What a control removes on its own, and what comes back if it is dropped, turns a threat list into a build order.

What it does not do: connect to a real system, detect injections, or verify a real identity. The severity weights and scenarios are written by hand, so the figures compare controls inside this model and say nothing about a real product.

## Run it

```bash
pip install -e ".[dev]"
uvicorn blast.api:app --port 8080     # http://localhost:8080
python -m blast.radius                # release gate, exit 1 if it fails
pytest -q
```

Set `LLM_GATEWAY_URL` to let a model play the agent.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database; 256 MB container, `GET /health`, `$PORT`.
- **Controls** (`gate.py`): account binding, step-up identity level per tool, no writes after the agent reads text the person did not type, destinations limited to contacts on file, human approval for clinical changes, account recovery and refunds over $50. Deny beats hold, hold beats allow. Unknown tools are denied.
- **Blast radius** (`radius.py`): every tool, called with the attacker's arguments, from four entry points. Reach is the sum of severity (1 to 5) over calls that run with no hold.
- **Model** (`agent.py`): proposes `{"calls": [...]}`; anything that is not a known tool with scalar arguments is rejected and the scripted worst case is used, with a label saying so.
- **API:** `POST /api/run`, `/api/radius`, `GET /api/world`, `/api/value`, `/api/telemetry` (per-control counts since start, in memory).
