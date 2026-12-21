# Platform architecture review

[![ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)

A working tool for the three jobs a platform architect does across several product lines: decide build versus buy, gate an AI model before it ships, and find the engineering-standards gaps worth fixing once for everyone.

## Try it (about 3 minutes)
**A. Build versus buy.**
1. Pick "Build, buy or adopt open source for the ML platform?" and press **Evaluate**. Buying a managed platform is fastest, but it is hard to undo, so the review recommends the open-source option and says why.
2. Slide the weight toward long-term fit, or edit any score, and watch the recommendation change. Raise peak requests per second to see replicas, spares and four quarters of growth.

**B. AI model lifecycle gate.**
3. Choose "intake triage classifier v2" and press **Run the gate**. Evaluation passes, but personal-data redaction and monitoring do not, so the verdict is hold, with the blocking reason.
4. Choose the other release: every gate passes and it is promoted. Untick any check, or lower the eval score, to see the verdict move.

**C. Engineering standards across product lines.**
5. Press **Check conformance**. Four services from three product lines are scored against six standards. Where a gap appears in half the services or more, the review says to fix it once as a shared platform capability instead of per team.

## Why it is built this way
- Speed now and long-term fit are scored apart, then blended by a weight you set, so the trade-off is visible instead of hidden in one number.
- Reversibility decides ties: a fast option you can undo ships first; a fast option you cannot undo has to win on its merits.
- A model is promoted only when the checks that cannot be fixed later (data redaction, rollback, human review, evaluation) pass.
- A standard missing in many services is a platform gap, not a team failing.

## Technical details
- Python 3.11, FastAPI, pydantic; no database and no model call. State is request-only, so the container is stateless.
- `src/review/core.py`: scoring, recommendation rule, k-of-n availability, error budget, decision record. `lifecycle.py`: model gate. `standards.py`: conformance and shared-gap rule. `api.py`: `GET /health`, `GET /api/scenarios`, `GET /api/samples`, `POST /api/evaluate`, `/api/lifecycle`, `/api/standards`. `ui.py`: the single page.
- Replicas use a 70% target utilisation; availability is the binomial chance that at least the needed number of replicas are up.
- Tests: `pytest -q` (scoring, gate, conformance, validation, capacity, API).
