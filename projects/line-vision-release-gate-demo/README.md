# Line vision release gate

A new defect-detection model for a factory line can score better on average and still be worse where it counts. This compares the running model with a candidate and says ship or hold.

Live: https://line-vision-release-gate.demo.tanglement.ai

All data is made up. The built-in parts, scores and timings come from a seeded generator; no neural network, camera or line controller is involved.

## What it checks

- Every defect type in every condition (normal light, glare, motion blur, new bottle shape): no slice with 10 or more parts may fall by more than the allowed points.
- The 95th percentile time per part against the line's budget.
- The cost of missed defects and false rejects against the running model.

It also lists the parts only the running model catches, shows the reject signal a line controller would receive, and counts the frames close to the flag line as the next ones to label.

## Your own results

Paste or load a CSV on the page: `part,condition,truth,model,label,score,latency_ms`, one row per part per model, `model` being `current` or `candidate`. Nothing is stored.

## Run

```sh
pip install -e ".[dev]"
uvicorn linegate.api:app --port 8080
pytest
```
