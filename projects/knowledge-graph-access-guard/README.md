# Knowledge graph access guard

An agent answers questions from a company knowledge graph. Every fact has a sensitivity label (public, internal, confidential, export-controlled) and an age, and the person asking has a role. This guard works out which retrieved facts that person may see, a model proposes which ones to cite, and code verifies every citation before an answer is released. The company, people and parts are invented.

Live: https://knowledge-graph-access-guard.demo.tanglement.ai

## Try it (about three minutes)

1. Click **Contractor asks about Helio Dynamics**. Retrieval returns five facts; four are above a contractor's clearance or stale, so a naive agent would leak them.
2. Click **Ask the model**. The label names the model and tier. A citation the role may not see, a stale fact, a fact retrieval did not return, a dropped permitted fact or a dishonest answer mode is blocked with the reason, then retried once. If no model answers the rule planner does and says so.
3. Click **Use the rule planner**, then **Approve** to get the evidence list and what was withheld.
4. Click **Try a risky change by hand** (cites export-controlled and confidential facts): refused.
5. Open **Engineer asks about the bracket**: the same export-controlled fact is allowed for a US-person engineer.
6. Click **Run evaluation**.

## Run it

```bash
pip install -e ".[dev]"
uvicorn kgguard.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn kgguard.api:app   # with a model
python -m kgguard.evaluate                # per-class scores, exit 1 on regression
pytest -q
```

## Why it is built this way

- **Permission is checked on the way out,** whatever the model says: citations must be retrieved, permitted for the role and fresh.
- **Honest answers.** If anything was withheld the mode must say partial; if nothing is usable it must refuse.
- **Nothing usable is dropped,** so the guard cannot be satisfied by refusing everything.
- **Works with no model at all.** Every model step has a rule-based path, so tests and the evaluation give the same numbers every run.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Proposals and the audit log live in memory.
- `domain.py`: eleven labelled facts, role clearances, keyword retrieval, the guard and the evidence renderer. Facts older than 90 days count as stale.
- Retrieval is a simple keyword match for the demo; a real system would use embeddings and a graph store with the same output check.
- `kit.py`: the propose, verify, retry loop (two attempts, the second one gets the rejection reasons), strict JSON parsing, and the gateway client. Model calls go through the shared gateway (`LLM_GATEWAY_URL`); an offline or unreachable gateway falls back to the rule planner and the page says which one answered.
- The evaluation scores the offline paths (analysis, guard, rule planner). It does not score the live model.
