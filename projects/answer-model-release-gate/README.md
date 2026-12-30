# Answer Model Release Gate

A tool for one question: may this newly fine-tuned model replace the one in use?

An assistant answers from a person's own records. Here a small ranker picks the record. The app fine-tunes it on a batch
of confirmed answers, blocks bad batches, compares the new version with the serving one, promotes or holds it, watches
traffic, and rolls back.

**Live demo: [answer-model-release-gate.demo.tanglement.ai](https://answer-model-release-gate.demo.tanglement.ai)**

All records and questions are invented. The model is a linear ranker over word-pair features, trained in the request. It
stands in for a transformer; the release steps around it are what the demo shows.

## Try it

Press **Start the guided tour**. It promotes a good batch, holds a biased one, rejects a leaked one, raises an alarm on new
wording, retrains and measures again.

## Checks

| Stage | Check |
|---|---|
| Data | at least 60 rows; no test question among them |
| Release | NDCG@5 and first-answer accuracy not lower; no source down more than 5 points; p95 ranking time under 25 ms; size under 64 KB |
| Monitoring | alarm when first-answer accuracy falls more than 10 points below its value on the release test set |

The option **Shrink to 8 bits** drops near-zero weights and rounds the rest, then runs the same checks on the smaller model.

## Run

```
pip install -e ".[dev]"
uvicorn amgate.api:app --port 8080
pytest
```

State is kept in memory per browser tab and is lost on restart.
