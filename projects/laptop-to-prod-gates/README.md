# laptop-to-prod-gates

"It works on my machine" is usually a difference nobody checked: another Python version, an unpinned library, a setting that only exists in production. This tool runs one set of promotion gates over a Python service, the same way on a developer's laptop and in CI, and says which file and line to change.

**Live:** https://laptop-to-prod-gates.demo.tanglement.ai. The services belong to an imaginary home-care software team. All data is synthetic and nothing is deployed.

## Try it in three minutes

1. The **Visit scheduler API** is already loaded and checked against prod. Five gates fail: the laptop runs an older Python, a library is unpinned, a database password sits in the prod values file, a setting exists only in prod, and prod has one replica.
2. Click a file and line under any finding. The editor jumps there. Fix it and press **Run gates**.
3. Switch **Promote to** `staging`: the prod-only problems drop away.
4. Press **Ask the model** for a plain-words answer to "why can't I ship?".
5. Load **Shift change event worker**: no dead-letter queue, no idempotency key, a `:latest` tag.
6. Load **Care plan API**. Everything passes. **Promote** to prod is still refused until someone puts their name on it.
7. At the bottom, **Run the labelled breakages** shows the checker catching each fault with the right gate.

From a terminal:

```
pip install -e .
promogates sample visit-scheduler /tmp/svc
promogates check /tmp/svc --to prod     # exit 1, with file:line and the fix
```

## Why it is built this way

- **One package, two places.** The laptop command and the CI step call the same code, and the verdict id is a hash of the results, so a disagreement is visible.
- **Gates are cumulative.** Promoting to prod checks dev and staging too, so the image that reaches prod is the one that was tested.
- **Code decides, the model explains.** A model never passes or fails a gate. Its answer is discarded if it names a file or number that is not in the findings.
- **Every failure carries its fix.** A platform team is only useful if the person who is blocked can unblock themselves.

## Run it

```bash
cd projects/laptop-to-prod-gates
pip install -e ".[dev]"
uvicorn promogates.api:app --port 8043     # http://127.0.0.1:8043
pytest -q
python -m promogates.evaluate              # exit 1 if any labelled case is missed
```

## Technical details

- Python 3.11, FastAPI, PyYAML, one static page. `engine.py` holds the gates as pure functions over a dictionary of files; `cli.py` and `api.py` are thin callers.
- Gates: toolchain (`.python-version`, `Dockerfile`, CI), pinned dependencies, secrets by reference (`ssm:/` or `vault:`), config parity across Helm values and `.env.example`, one image digest across environments, Kubernetes limits, probes and replicas, dead-letter queue and idempotency key for event consumers, Datadog service/env/version tags and monitors.
- Model: set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint. Without it the answer is written by code and labelled that way.
- Limits: it reads the simplified service layout shown in the editor, not an arbitrary repository or rendered Helm templates. The secret check goes by key name, so a secret under an innocent name gets through. Promotion is simulated and the approver name is not authenticated. The labelled cases guard against regressions; they do not measure faults nobody thought of.
