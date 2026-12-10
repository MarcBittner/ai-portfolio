# Grid command path tracer

A grid event is about to start and a command has to get from the cloud decision to a battery on a customer site, then show up as power at the meter. When it does not, the question is where it stopped and whether anyone needs to be woken up. This board follows one command hop by hop, shows the hop where it stalled, lets a model propose the response, and checks that proposal against safety rules before a runbook step exists. All sites and numbers are invented.

Live: https://grid-command-path-tracer.demo.tanglement.ai

## Try it (about three minutes)

1. The page opens on a command that never reached the site gateway, four minutes before the event. The hop is outlined in red and the current response is "wait".
2. Press "Ask the model" (or "Use the rule planner"). A passing answer fails over to the cellular link and pages nobody, because the fix lands in time. Each rule shows pass or fail, and the page says which one answered.
3. Press "Approve" to get the runbook step, with how to verify it and a timeline ready for the postmortem.
4. Click Site B, where the battery controller did not accept the command, then press 'Try "just resend it, page nobody" by hand'. It is blocked, because the command may already have run, and Approve returns an error.
5. Click Site E: the command is still inside its time budget, so the page that was sent for it is flagged as noise.
6. Press "Run evaluation" for per-class scores of the offline paths.

## Run it

```bash
pip install -e ".[dev]"
uvicorn gridtrace.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn gridtrace.api:app   # with a model
python -m gridtrace.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- **A time budget per hop.** "The command failed" is not actionable. "The broker has it and the site gateway never saw it" is.
- **Delivered means power at the meter.** An accepted command that moves no power is still a missed event.
- **Never send twice to physical equipment on a guess.** Once the controller may have received a command, a person reads its state first.
- **Page on real impact only.** An automated fix that finishes before the event needs no page; a command inside its budget needs nothing at all.
- **The model never touches equipment.** It proposes three fields; code accepts or rejects them, and a person approves.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory. The hop timings are sample data typed into the page, not a live broker or industrial protocol.
- **Hops and budgets** (`domain.py`, seconds after the instruction): cloud decision 10, message broker 12, site gateway 20, battery controller 30, power at the meter 90. The first hop not seen is where the command is; inside its budget it is "in flight", past it the hop is stalled. A down grid operator tunnel is reported as its own fault.
- **Automated fixes:** restart the tunnel (90 s), resend a command the broker never took (20 s), fail over to cellular (60 s). Each is tried once. Everything else pages the on-call (900 s).
- **Page and notice:** page when only a person can fix it or the fix cannot finish before the event; tell the control room when the event will probably be missed.
- **Change checks:** no resend once the controller may have the command, an open page cannot be cancelled on a stalled command, a sent notice cannot be withdrawn.
- `kit.py`: the propose, verify, retry loop (two attempts, the second gets the rejection reasons), strict JSON parsing, and the gateway client (`LLM_GATEWAY_URL`). An unreachable gateway falls back to the rule planner and the page says so.
- The evaluation scores the offline paths (diagnosis and rules, guard, rule planner). It does not score the live model.
