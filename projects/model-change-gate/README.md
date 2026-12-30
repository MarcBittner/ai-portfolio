# Model Change Gate

Is one combined guardrail model safe to swap in for several older ones?

The average catch rate can rise while one attack type gets much worse. This demo compares four
older single-purpose detectors with one combined model on the same labelled prompts, per attack
type and per wording (plain, disguised spelling, Spanish, French), lists what would be lost,
maps the losses by technique, and lets you add training data and retrain until the release rules
pass or you decide they should not.

**Live demo:** https://model-change-gate.demo.tanglement.ai

## What is real and what is not

- All prompts, names and numbers are made up.
- The detectors are small logistic regressions on word and character n-grams, written in plain
  Python and trained when the app starts. They are not language models and use no ML framework.
- The test set is small (191 prompts, as few as two in a box) and built from a few sentences per kind. Picking fixes by
  looking at it flatters the result; a real release needs a second, unseen set.

## Run

```
pip install -e ".[dev]"
uvicorn model_change_gate.api:app
pytest -q
```
