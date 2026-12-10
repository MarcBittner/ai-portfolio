# loan-intake-release-gate

An engineering team that uses AI to read mortgage documents has two questions every week: is it safe to ship this change to the AI workflow, and are the AI tools the team uses actually helping it deliver? This page answers both with numbers you can check.

**Live:** https://loan-intake-release-gate.demo.tanglement.ai · all documents and team figures are made up.

## Try this (about three minutes)

1. **Read a document.** Pick *Appraisal draft, value not yet set* and press **Read it**. The value is blank and goes to a person, although a contract price sits one line above. Press **Ask the model** to have a small live model try; whatever it answers is checked against the page.
2. **Press "Prompt change: never leave a field blank".** It is **blocked**: it would record the contract price as the appraised value, and a beginning balance as an ending balance.
3. **Press "Cost change: send only the top of each page".** Blocked too. Nothing is wrong, but fields that were read today are now missed.
4. **Press "Refactor".** It ships.
5. **Show the scorecard.** Two AI steps are ready to roll out. The agent that writes pull requests is much faster but causes more incidents, so it needs work first. The review step has too few changes to judge.

## Why it is built this way

- A blank field costs a few minutes of a processor's time. A wrong field can change a lending decision. The gate counts the two separately and blocks on either getting worse.
- A model's answer is a proposal. Code accepts it only when the document says the same thing.
- Cycle time alone rewards shipping fast and breaking things, so a workflow is rolled out only when incidents do not rise, and no call is made from a handful of changes.

## Run it locally

```bash
cd projects/loan-intake-release-gate
pip install -e ".[dev]"
PYTHONPATH=src uvicorn intake.api:app --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on **Ask the model**. Without it the page says the rules answered.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database. 256 MB container, `GET /health`, `$PORT`.
- **Labelled set** (`documents.py`): 8 documents (pay stubs, W-2s, bank statements, an appraisal and a draft), 18 fields, including fields whose correct answer is blank.
- **Gate** (`gate.py`): a change is blocked if it produces more wrong values than production, or its accuracy is lower.
- **Proposed changes** (`extract.py`): deterministic functions standing in for a prompt change, a context cut and a refactor.
- **Scorecard** (`delivery.py`): median cycle time, incident rate and rework rate with and without each step; at least 10 changes on each side before a verdict. Rework is shown but does not decide.
- **Model:** the shared gateway; the page labels the tier that answered and says when it fell back to rules.
