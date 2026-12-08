# fleet-patch-rollout-verifier

Rolls a mandatory security update across a fleet in staged, jittered waves, then checks independently that the update actually landed everywhere it was meant to. It turns the result into machine-readable compliance evidence.

The fleet is synthetic: 60 hosts in a GovCloud-style layout (36 single-tenant appliance VMs for six tenants, 24 shared-service hosts, four accounts, two regions). 56 of them use the affected crypto library. Everything runs in simulation; nothing touches a real system.

## What to try (about three minutes)

1. Press **Try all at once**, then **Approve plan**. It is refused: one wave would touch 100% of the fleet and every tenant's appliances at the same time.
2. Press **Plan staged rollout**. Five waves (a canary, then 15%, 25%, 25% and 30%) with start times jittered inside each account's maintenance window and no tenant losing more than half its appliances in one wave. Press **Approve plan**, then **Run all waves**. Tick "inject a bad patch" first to watch the rollout halt after the canary instead.
3. Press **Verify**. The agents report 92.9% patched. A probe of what is actually running says 73.2%. Five root causes explain the gap:
   - hosts in one account never reached the package repository;
   - one service was patched on disk but never restarted, so the old library is still loaded;
   - one tenant's appliances came back with FIPS crypto mode off;
   - one region's inventory collector stopped reporting, so those hosts cannot be verified;
   - one golden image still bakes the old version, so a replaced host would be vulnerable again.
   Two hosts that timed out once, retried and verified are not reported as findings.
4. Press **Explain** on a finding. A language model words it; code checks that every number and host id it states was computed and that the cause survived. Tick "simulate a wrong model answer" to watch the check reject one.
5. Open **Proposed change** on a finding, approve it and run the simulated apply: the verified share rises. The golden-image rebuild covers 8 hosts (14.3%, limit 12%), so approval is refused until narrowed to a two-host canary.
6. **Evidence** shows four KSI-style indicators with a re-verify date three days out, the POA&M items for what is still open, the JSON record, and a monthly summary the model can word. **Eval** scores the verifier against planted problems on fleets it was not tuned on, next to a baseline that trusts the agents' reports.

## Why it is built this way

- **Code plans and verifies, the model explains.** Waves, limits, counts, percentages and findings come from deterministic code. The model only words an explanation or the monthly summary, and a wrong number, an unknown host or a lost cause sends the page back to the template text.
- **Agent reports are not evidence.** "Installed" is what the agent says; the verifier checks the running version, FIPS mode, evidence freshness and the image the host would be rebuilt from.
- **Honest about the model.** The page says which tier answered. A small CPU model or the gateway's offline tier is labelled as such.
- **Every change is proposed, approved, applied in simulation and audited,** and the blast-radius limit is enforced by the server, not just the button.
- **A host that failed once and recovered is left alone.** Findings need a group of hosts sharing a cause.

## Run it

```
docker build -t fleet-patch-rollout-verifier .
docker run -p 8080:8080 -e PORT=8080 fleet-patch-rollout-verifier
# optional model: -e LLM_GATEWAY_URL=https://<gateway>
```

Without Docker: `pip install -e ".[dev]"`, then `uvicorn rollout.api:app`, `pytest -q`, and `python -m rollout.evaluate`.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Rollout, proposal and audit state live in memory and reset on restart (or with **Reset demo**). Non-root container on `$PORT`, health at `GET /health`.
- `fleet.py` generates the seeded fleet and the answer key; `waves.py` builds the plan (round-robin across host groups, per-host jitter from a hash, 35% wave limit, 50% per-tenant limit) and executes waves with a halt rule at 40% failures; `analyse.py` verifies hosts and groups findings (minimum group size per cause); `remediate.py` proposes diffs with a 12% blast limit and a canary; `evidence.py` builds the indicator and POA&M record.
- The evidence record is OSCAL-inspired JSON, not schema-validated, and the indicator names are illustrative.
- Eval: `python -m rollout.evaluate` scores four development and four held-out seeds (recall, precision, right fix, plan checks) and exits non-zero below the gate. Planted problems come from the generator and findings from the verifier.
- Model path: `POST {LLM_GATEWAY_URL}/v1/chat/completions` through the shared gateway, sent as the caller's visitor id; a failure degrades to template text with an error label.
- Memory 256 MB, 0.5 CPU (`oracle.conf`).
