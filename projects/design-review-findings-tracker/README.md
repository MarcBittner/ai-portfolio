# Design review to tracked findings

![Design review to tracked findings](docs/screenshot.png)

A product security review is only worth something if each risk ends up fixed, or accepted by a person who is allowed to accept it. This demo takes a short design description for a platform that fights phishing and impersonation on Google Cloud, finds the threats it leaves open, and runs each one to closure: owner, deadline, retest, exception, leadership report.

Live demo: https://design-review-findings-tracker.demo.tanglement.ai

All designs are synthetic.

## Try it (about 3 minutes)

1. **Review the crawler design and file findings.** A worker fetches reported phishing sites as the default service account and lets a model read the page. Four threats open: request forgery, prompt injection, broad IAM and a public bucket. Each quotes the sentence that triggered it and gets an owner and a deadline.
2. **Ask the agent to act.** It proposes closing without proof, approving its own exception, lowering a severity and a year-long exception. Code refuses all four. A close that cites a revised design with the control passes, and still waits for a person.
3. **Retest.** The first finding closes because the new design states the control, not because someone ticked a box.
4. **Accept a risk for 30 days, then jump 45 days.** The exception expires, the finding reopens, missed deadlines show as overdue, and the leadership summary updates.
5. Optional: have the model write the leadership update. Code rejects it if it cites a finding that is not open or states a number it did not compute.

## Why this fits a product security role

- **Architecture review and threat modeling:** threats come with the quoted evidence, the impact in plain words and one concrete fix.
- **Vulnerability management to resolution:** ownership, deadlines, retest, documented and expiring risk acceptance, audit trail.
- **AI-assisted workflows with human oversight:** the agent proposes, the rules and a person decide.
- **Google Cloud guardrails:** IAM scope, service account keys, metadata server access and public buckets are in the threat library.
- **Communicating risk:** one summary for leadership, one ticket per engineering owner.

## What it does not do

It matches sentence patterns, so a control described in unusual words shows as a false gap. It does not scan code or cloud accounts, and it connects to no ticket system. State is in memory.

## Run it

```
pip install -e ".[dev]"
uvicorn drft.api:app --port 8080
python -m drft.evaluation
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page, no database. 256 MB container, `GET /health`, `$PORT`.
- `data/threats.json`: ten threats, each with severity, owning team, trigger patterns, control patterns, impact and fix. A gap is a trigger sentence with no control sentence.
- `tracker.py`: deadlines are 14 days (high) and 45 days (medium). Only the head of security can accept a high risk; exceptions need a written reason and expire within 90 days. Agent proposals are dry-run through the same functions and rolled back.
- `evaluation.py`: precision and recall of gap detection over ten labelled designs, gate at 90%. The designs were written alongside the rules, so the gate catches regressions and says nothing about accuracy on real documents.
- Model path: set `LLM_GATEWAY_URL` to an OpenAI-style chat endpoint. Without it every feature but the model-written update works.
