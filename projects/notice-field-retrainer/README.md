# Notice field retrainer

A small model reads capital call notices, capital account statements and K-1 summaries. When a new
administrator sends a new layout, it starts picking the wrong numbers. Reviewer corrections retrain it,
and a release gate decides whether the new version ships. All funds, administrators and amounts are made up.

**Live demo: [notice-field-retrainer.demo.tanglement.ai](https://notice-field-retrainer.demo.tanglement.ai)**

## What a visitor can do
- See accuracy on held-out test documents, by administrator and by field, with example misses.
- Correct fields in a review queue ordered by how unsure the model is.
- Retrain and compare the new version with the one in use, field by field.
- Feed it careless labels and watch the gate hold the result.
- Follow a four step tour.

## How it works
Every amount or date in a document is a candidate. An averaged perceptron scores each one from the words
around it and its position. The gate ships a new version only if it gets more test fields right and no
field gets worse. Test documents are never used for training.

## Limits
This is a small linear model, not a language model: it shows the loop around a model, not the model.
The documents are short, generated text, so there is no OCR or PDF parsing. Nothing is saved: a reload starts over.

## Stack
Python 3.11, FastAPI, plain JavaScript. No model service and no keys.

## Run
```
pip install -e '.[dev]'
pytest
uvicorn noticefield.api:app --app-dir src --port 8080
```
