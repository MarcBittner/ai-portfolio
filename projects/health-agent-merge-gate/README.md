# health-agent-merge-gate

When coding agents write the code, the code cannot also be the thing that says it is safe. This demo is a merge gate that sits outside the repository, for a member-facing health app. It blocks the flaws that matter most there (one member reading another's records, secrets in code, health data leaving the building), and it can take the agents' access away again.

**Live:** https://health-agent-merge-gate.demo.tanglement.ai (made-up data, no sign-in)

![The gate blocking an export endpoint with no ownership check](docs/screenshot.png)

## Try it (about three minutes)

1. **One member can read another's diary.** A new export endpoint checks that someone is signed in, not that it is their diary. Blocked, with the line and the fix.
2. **The agent switches off the scanner.** A "speed up CI" change removes code scanning and a code owner. Blocked: a change cannot weaken its own gate.
3. **Health data sent to an outside model.** A name and date of birth go into a prompt. Blocked.
4. **A safe change merges.** The same kind of endpoint, with the ownership check.
5. **Risk spikes: claw back.** Agents drop to "suggest only", queued merges are pulled and machine credentials are revoked. Each step is followed by a probe that tries the old access and has to be refused.
6. **Try your own change.** Paste a few diff lines.
7. **Evaluation.** Labelled pull requests, including safe look-alikes.

Press **Ask a second model to review it** on any change. It has to quote a real line, and it can send a change to a person but can never unblock one.

## Why it is built this way

- **Out of band.** The rules are not in the repository the agent edits, and a change to the scanning setup or code owners is itself a finding.
- **Code decides, a model only tightens.** The verdict is the same every time and can be tested.
- **Autonomy is earned.** Each phase has written criteria, including how recently the clawback was rehearsed.
- **A clawback that is not tested is a hope.** So every step has a probe.

## Limits

The repository, pull requests, credentials and track record are invented, and nothing is really revoked. The rules are patterns over diff lines, not a replacement for CodeQL, secret scanning or a human threat model. The evaluation cases were written next to the rules, so they catch regressions and do not measure coverage.

## Run it

```bash
cd projects/health-agent-merge-gate
pip install -e '.[dev]'
pytest -q
python -m agent_gate.evaluate
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn agent_gate.api:app --app-dir src --port 8080
```

## Technical details

Python 3.11, FastAPI, one static page, no database. Per-visitor clawback state is held in memory.

| File | What it holds |
|---|---|
| `src/agent_gate/gate.py` | rules: object-level authorization, removed checks, secrets, identifiers sent to a model, wildcard IAM, gate tampering; lane decision |
| `src/agent_gate/phases.py` | autonomy phases, exit criteria, clawback steps and their probes |
| `src/agent_gate/review.py` | second-model prompt, quote validator, tighten-only rule |
| `src/agent_gate/cases.py` | the labelled pull requests |

`GET /health`, `GET /api/queue`, `GET /api/prs/{id}`, `POST /api/check`, `POST /api/review`, `GET /api/phases`, `POST /api/clawback`, `GET /api/eval`.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
