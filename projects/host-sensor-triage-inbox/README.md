# host-sensor-triage-inbox

![Host sensor events to a triaged inbox](docs/screenshot.png)

Host sensors (eBPF-style: process starts, outbound connections, module loads) produce a stream of raw events. This page takes one alert group at a time and produces one inbox item: severity, the events that justify it, the hosts affected, the owning team and the next steps. A model proposes the item; code re-derives every field from the detection rules and the host inventory and rejects a proposal that disagrees. Routing is simulated.

**Live:** https://host-sensor-triage-inbox.demo.tanglement.ai · all data is generated and fictional; approving simulates the change.

## Try this (about three minutes)

1. **A shell inside the VM jailer.** Press "Run it": severity p1, page the virtualization security team, with the drain-and-snapshot steps. Press "Route it (simulated)".
2. **Download, then call out.** Two workers, one unknown destination: the item lists both hosts, not just the first.
3. **Signed module load.** Suppressed as noise with the rule id as the reason.
4. **Lone exec on an old kernel.** Low severity plus a coverage ticket: that kernel has no connect probe, so absence of a network event proves nothing.
5. **Bad proposals.** Five wrong inbox items (downgrade, invented event id, wrong owner, missed host, paging on noise). Each is rejected with the reason.

## Why it is built this way

- Detection stays deterministic and testable; the model's job is the write-up, and a write-up that contradicts the rules never reaches a human.
- Every cited event id is checked against the group, so a model cannot cite evidence that does not exist.
- Sensor coverage gaps are reported, because a quiet host on a kernel without a probe is not a clean host.

## Run it locally

```bash
cd projects/host-sensor-triage-inbox
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Rules** (`domain.py`): shell spawned by the jailer is p1; a binary run from /tmp or /dev/shm with an unknown outbound call is p2, without one p3; a module load by the signed deploy agent is noise.
- **Inventory:** four synthetic hosts with a role, kernel version and the probes that kernel supports; the role decides the owning team.
- **Verifier:** cited ids exist, a rule matches, severity, triggering events, affected hosts, owner and action all equal the re-derived values.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`; the `offline` tier counts as no answer and the page says so. A reply must be one JSON object; anything else falls back to the deterministic answer.
- **Eval** (`evaluate.py`): every case plus every bad proposal, offline. Gate: all pass. The cases are authored for this repo, so the eval gates the rules, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** approving simulates the change; restart clears the audit list.
