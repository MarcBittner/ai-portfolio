# Client brief to build plan

[![ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Client work starts with a messy paragraph and ends with a system that has to match what the client meant. This small web service shows that gap being closed in two steps.

**1. Brief to plan.** Paste what a client wrote. The service splits it into numbered requirements, marks each as a feature or a quality target, sketches the API endpoints, writes acceptance tests (including "someone without the role is refused"), and lists the questions to ask back, such as "fast: how fast?" or "etc: finish the list". The estimate range widens with every unanswered question.

**2. Existing code review.** Paste a Python file. The service reports defects with line numbers (SQL built from text, a database call inside a loop, a hard-coded key, a swallowed error, a network call with no timeout) and gives architecture changes that fix the pattern rather than the line.

## Try it (3 minutes)

1. Open the live page. A sample plumbing-company brief is loaded; press **Build plan**.
2. Read the open questions, then the API sketch and the acceptance tests.
3. Switch to **Existing code review** and press **Review code**; match each finding to its line.
4. Edit the text and run again to see the plan change.

## Why it is built this way

Rules, not a model, so the same input always gives the same answer and a reviewer can read every rule. A model call can be added behind the same two endpoints without changing the page.

## Technical details

- Python 3.11, FastAPI, one static HTML page, no database. The review uses the standard `ast` module.
- `POST /api/plan {brief}` and `POST /api/review {code}`; input is length-limited and validated; `GET /health`.
- `src/brief_plan/brief.py` (requirements, questions, API, tests, estimate), `review.py` (rules and architecture advice).
- Tests: `pytest` in `tests/test_core.py`. Container: `Dockerfile`, listens on `$PORT`.
