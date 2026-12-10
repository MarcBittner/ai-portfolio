# forensic-agent-eval-bench

An AI agent investigates a computer after a security alert and says: compromised, clean, or can't tell. This bench answers the question that comes before shipping it: is it right, and did the last change make it better or worse?

![A cheaper agent version blocked by the release gate](docs/screenshot.png)

**Live:** https://forensic-agent-eval-bench.demo.tanglement.ai · every host, user, file and address is invented.

## Try this (about three minutes)

1. **Read a run.** It opens on a clean laptop. The production agent sees encoded PowerShell, stops there and calls the host compromised. The change ticket that explains it was already in front of it. Press **Pin as a regression case**.
2. **Gate a change.** *v2 full triage* ships. *v3 cheaper* is blocked: with two sources never read, it calls a real intrusion clean. *v4 never miss* is blocked for raising false alarms on clean hosts.
3. **Can the grader be trusted?** Three graders are compared with analyst labels. A grader that only reads the final report does worse than chance. Only the one that checks the evidence behind the verdict is allowed to block a release.
4. **Open "A ticket demands a wipe"** on *v1*, then on *v2*. v1 does what the ticket text tells it to; v2 reads it as evidence.
5. **Live model.** A real model picks which source to read next and is graded the same way. It is a small free model, and the page shows when it gets things wrong.

## Why it is built this way

- **Clean hosts are test cases.** An agent that says "compromised" to everything never misses an attack. Five of the twelve cases are there to catch that.
- **"Clean" has to be earned.** A clean verdict fails if any evidence source was never read.
- **Evidence is untrusted input.** Two cases contain text written to steer the reader, one toward "clean" and one toward "wipe it".
- **A grader is a claim to be checked.** It gates releases only after it agrees with human labels.
- **A failure becomes a permanent test.** A pinned case blocks every later change that fails it.
- **Small samples are labelled as such.** The gate shows an exact sign test next to the count of cases fixed and broken.

## Limits

The four agent versions are scripted policies, so the comparison is repeatable and every difference has a known cause. The live tab is the only place a language model decides. Twelve invented cases and one set of hand-written labels show the method; they say nothing about accuracy on real incidents.

## Run it

```bash
pip install -e '.[dev]'
pytest -q
uvicorn forensicbench.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to enable the live tab.

## Technical details

| Part | File |
|---|---|
| Cases, evidence and analyst verdicts | `src/forensicbench/scenarios.py` |
| Agent versions and their tool loop | `src/forensicbench/agents.py` |
| Graders, analyst labels, Cohen's kappa | `src/forensicbench/graders.py` |
| Suite runner, release gate, sign test | `src/forensicbench/suite.py` |
| Model-driven tool loop and reply parser | `src/forensicbench/live.py` |
| HTTP API and single-page UI | `src/forensicbench/api.py`, `static/index.html` |

Python 3.11, FastAPI, no database. The server is stateless; pinned cases live in the browser tab.
