# Dispensing anomaly explainer

Hospital pharmacies have to account for every controlled-substance dose. This demo finds the odd patterns in a month of cabinet activity and explains each one in plain English, without letting a language model get a number wrong or point a finger. All data is invented.

**Live:** https://dispensing-anomaly-explainer.demo.tanglement.ai

![A flagged case with its figures and explanation](docs/screenshot.png)

## Try it (about three minutes)

1. The top case is already open. The red boxes are the figures that broke a rule, each next to the unit's peer median.
2. Press **Write with the model**. The reply is shown only if it passes all four checks. If it fails, you see the rejected text, the reason, and a version built by code.
3. Press **Try a wrong explanation**. A wrong count and an accusation are added on purpose, and both are caught.
4. Open **RN-117**, listed for contrast. It is the busiest person by far and is not flagged, because every dose is accounted for.
5. Open **Eval gate**, then **Monitoring and audit**.

## Why it is built this way

- **Rules decide, the model words.** Detection is one SQL query and four thresholds. Anyone can read why a case was raised.
- **Output is checked, not trusted.** An explanation must name the right clinician, use only computed figures of the right type (a count cannot pass as a percentage), state every headline figure, and avoid accusation or guessed causes.
- **A person decides.** The system raises cases. A reviewer chooses to investigate or dismiss, gives a reason, and both are logged.
- **It still works when the model does not.** If the model is down, busy or wrong, the page shows the explanation built by code.
- **Non-deterministic output gets a gate.** The eval plants five kinds of error into correct explanations and fails the build if any slips through. Live calls are counted by rejection reason, which is the number to alert on.

## Limits

- Synthetic data, with the unusual patterns planted by the generator. Nothing here says how the rules would perform on real records.
- The checker matches numbers by type, not by meaning: a count attached to the wrong noun could pass.
- The accusation filter is a word list.
- Single process, in memory. No sign-in, and nothing here is built or certified for patient data.

## Run it

```bash
pip install -e '.[dev]'
pytest -q
python -m dispex.evals
uvicorn dispex.api:app --app-dir src --port 8080
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to turn the model on.

## Technical details

Python 3.11, FastAPI, SQLite, one static page.

| File | What it does |
|---|---|
| `src/dispex/data.py` | seeded synthetic month: 24 clinicians on 3 units, dispenses and their outcomes |
| `src/dispex/rules.py` | the SQL rollup, peer medians and thresholds |
| `src/dispex/explain.py` | the deterministic explanation, the model instruction and the four checks |
| `src/dispex/evals.py` | planted-error eval; exits non-zero when the gate fails |
| `src/dispex/llm.py` | gateway client with retry and a typed failure |
| `src/dispex/api.py` | HTTP API, audit log, rejection counters and reply latency |

The container runs as a non-root user on a read-only filesystem with 256 MB of memory.
