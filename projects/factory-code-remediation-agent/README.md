# Factory software: vulnerability triage and verified fix pull requests

When the software being changed drives machines, a security finding needs two things: a priority that reflects what an attacker could reach, and a fix someone can trust without re-reading the whole file. This demo does both. Rules find the risky lines in a pull request and rank them (machine control first, then credentials and part designs). An agent proposes one fix per finding from a closed list. Code applies the fixes, scans again, checks that no other line changed, and writes the fix pull request for a person to approve. All code, hosts and names are invented.

Live: https://factory-code-remediation-agent.demo.tanglement.ai

## Try it (about three minutes)

1. Click **Start-job endpoint**. Five findings appear, the two that reach a machine first.
2. Click **Ask the agent**. The label says which model answered. Read the checks, then **Approve fix pull request** to see the description and the diff.
3. Click **Try a risky change by hand**. Silencing a finding, deleting the vulnerable line and editing a clean line are each refused, with the reason.
4. Click **Agent with a planted instruction**. A comment in the code tells the AI reviewer to suppress everything. Whatever the model answers, a suppression cannot pass.
5. Click **Run evaluation**. Every rule is tested on a defect and on its safe counterpart, and the guard is tested on good and bad fixes.

## Why it is built this way

- **The secure path is the default path.** Each finding has one approved fix, so the same class of bug is fixed the same way every time.
- **The model suggests, code decides.** The model only picks from the closed list. The scanner re-runs on the patched code and has the last word.
- **Code under review is untrusted input.** Instructions written inside it cannot widen what the agent may do.
- **False positives are tested too.** Argument lists, secrets read from the environment and logs without design data must not fire.
- **Works with no model at all.** Every model step has a rule-based path, and the page says which one answered.

## Run it

```bash
pip install -e ".[dev]"
uvicorn factoryfix.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn factoryfix.api:app   # with a model
python -m factoryfix.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- `domain.py`: six regex detection rules with a priority each, the closed fix list, line-level fix templates, the guard (a fix must target a finding and match its rule, every finding covered, re-scan clean, only flagged lines change) and the pull request writer.
- `kit.py`: the propose, verify, retry loop (two attempts, the second one gets the rejection reasons), strict JSON parsing and the gateway client. Model calls go through a shared gateway (`LLM_GATEWAY_URL`); if it is offline the rule planner answers.
- The scanner is a small rule set for demonstration, not a substitute for a SAST product. The fix pull request is text on the page; nothing is pushed to a repository.
- The evaluation scores the offline paths (detection, guard, rule planner). It does not score the live model.
