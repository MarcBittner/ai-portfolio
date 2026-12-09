# ai-workload-readiness-assessor

Getting AI to run in production on AWS is mostly platform work: GPU pods that land on the right nodes,
autoscaling on a signal that means something for a model server, metrics for inference latency and token
throughput, Bedrock access scoped to the models actually used, an encrypted vector store, safe rollouts,
a cap on spend per request, and a human in the loop for any agent that touches production. This app is
the readiness assessment for that. Paste a client's serving platform spec. Code scores it against nine
rules. A model puts the remediation in order and writes the note to the client's engineering lead; code
rejects any remediation that is not a real finding, applies the rest, and scores the result again.

Live: <https://ai-workload-readiness-assessor.demo.tanglement.ai>. All specs are fictional.

## Try it (about three minutes)

1. The first sample is a platform with every control in place. No findings.
2. Pick **Bedrock access too wide** and press *Run the review*. Two security findings come from code. The
   page shows the model's remediation order, the tier that answered, and the spec after the fixes.
3. Pick **Runbook agent without approval**. A comment in the spec tries to waive the review; it is ignored.
4. Pick **Cost runaway risk**, then edit a value in the text box and run again.
5. Press *Run eval* for per-class precision and recall over six labelled specs and the regression gate.

## Why it is built this way

- **Code decides, the model narrates.** Findings and the repaired spec come from tested rules. The model
  may only name codes that were found; invented ones are shown as rejected.
- **No model, still an answer.** If the gateway is off or answers from its offline tier, the rule table
  makes the fixes and the page says so.
- **Measured.** The eval fails when a sample is misjudged or a fix leaves findings behind.

## Run it

```bash
docker build -t readiness .
docker run --rm -p 8080:8080 -e LLM_GATEWAY_URL=<gateway url> readiness
```

## Technical details

- Python 3.11, FastAPI, one container, no database; the spec is INI, parsed with the standard library.
- `domain.py` holds the rule table (check and fix per rule) and the samples. `engine.py` runs check,
  model, validation, fix, re-check and the eval. `llm.py` calls the shared gateway and refuses its offline tier.
- Rules: GPU node selector and toleration, autoscaling signal, AI metrics (inference latency p99, token
  throughput, endpoint health), Bedrock wildcard, vector store encryption and exposure, delivery strategy,
  GPU scale-to-zero, agent approval, per-request token cap.
- Tests: `pytest -q`.
