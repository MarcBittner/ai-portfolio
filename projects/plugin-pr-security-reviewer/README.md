# Plugin pull request security reviewer

A customer builds a plugin on a programmable EMR and opens a pull request. Detection rules flag the risky lines (SQL built from input, patient identifiers in logs, a committed secret, an open route, patient data over plain HTTP). A model picks one fix per finding from a closed list. Code applies the fixes, re-scans, and checks that no other line changed. A person approves. All code, hosts and names are invented.

Live: https://plugin-pr-security-reviewer.demo.tanglement.ai

## Try it (about three minutes)

1. Click **Five defects in one plugin**. Each flagged line is listed with the rule and why it matters.
2. Click **Ask the model**. The label says which model answered. A fix that does not match the rule, or that only silences it, is blocked with the reason and the model gets one retry. If no model answers the rule planner does and says so.
3. Read the checks, then **Approve** to see the patched code. Every other line is byte-identical.
4. Click **Try a risky change by hand**: suppressing a finding, deleting a vulnerable line and patching a clean line are each refused.
5. Open **Export endpoint** and **Clean pull request**; the clean one raises nothing.
6. Click **Run evaluation**: each rule is tested on a defect and on its safe counterpart.

## Run it

```bash
pip install -e ".[dev]"
uvicorn plugsec.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn plugsec.api:app   # with a model
python -m plugsec.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- **Code decides, the model suggests.** The model only chooses from a fixed list of fixes; the scanner re-runs on the patched code and has the last word.
- **False positives are tested too.** Parameterized queries, keys read from the environment and logs without identifiers must not fire.
- **No silencing.** A fix that adds a suppression comment or deletes the line is refused: it hides the finding without removing it.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- `domain.py`: five regex detection rules, the closed fix list, line-level fix templates, the guard (fix must target a finding and match its rule, every finding covered, re-scan clean, only flagged lines change).
- The scanner is a small rule set for demonstration, not a substitute for a SAST product.
- `kit.py`: the propose, verify, retry loop (two attempts, the second one gets the rejection reasons), strict JSON parsing, and the gateway client. Model calls go through the shared gateway (`LLM_GATEWAY_URL`); an offline or unreachable gateway falls back to the rule planner and the page says which one answered.
- The evaluation scores the offline paths (analysis, guard, rule planner). It does not score the live model.
