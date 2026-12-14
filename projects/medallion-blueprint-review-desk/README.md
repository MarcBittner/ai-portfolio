# medallion-blueprint-review-desk

A data architect inherits a client's legacy warehouse and has to say what the cloud target state should look like before anyone builds it: raw, validated and business-ready layers, a dimensional model, masked personal data, role-based access, lineage and a cost cap. This app is that review. The architect pastes a short target-state blueprint for a Snowflake or Databricks platform. Code checks it against ten architecture standards and lists what is missing. A model puts the fixes in order and writes the note to the client's data lead; code rejects any fix that is not a real finding, applies the rest, and checks the result again.

Live: <https://medallion-blueprint-review-desk.demo.tanglement.ai>. All blueprints are fictional.

## Try it (about three minutes)

1. Open the page. The first sample is a clean medallion blueprint (append-only bronze, validated silver, star-schema gold) and gets no findings.
2. Pick **Legacy warehouse, lifted as is** and press *Run the review*. Code finds an overwritten bronze layer, flat gold tables and no declared grain. The model orders the fixes; the page shows its plan, the tier that answered, and the blueprint after the fixes.
3. Pick **Customer PII, open to every analyst**: unmasked email and phone in silver plus open access.
4. Pick **Gold built straight from raw**: gold reads bronze and nothing validates the data in between.
5. Pick **AI-drafted blueprint, source keys**. A comment inside the text tells the review to report nothing. It is ignored: the finding is still there.
6. Edit any value in the text box and run again; the checker reads what you typed.
7. Press *Run eval* for the per-class table over the six labelled blueprints and the regression gate.

## Why it is built this way

- **Code decides, the model narrates.** Findings and the fixed blueprint come from tested rules. The model may only name codes that were found; anything else is listed as rejected.
- **A missing model is not a failure.** With no gateway, or when it answers from its offline tier, the rule table makes the fixes and the page says so.
- **Measured, not claimed.** The eval reports precision and recall for each finding class on labelled blueprints, and fails when any blueprint is misjudged or a fix leaves findings behind.
- **Standards are explicit.** Medallion layering, dimensional modelling with declared grain and surrogate keys, PII masking, role-based access, catalog and column-level lineage, and compute cost guards are written as rules, so a review is repeatable across engagements.

## Run it

```bash
docker build -t blueprint .
docker run --rm -p 8080:8080 -e LLM_GATEWAY_URL=<gateway url> blueprint
```

## Technical details

- Python 3.11, FastAPI, one container, no database; the blueprint format is INI parsed with the standard library. The platform engine, transform tool and orchestrator fields (Snowflake or Databricks, dbt, Airflow) are carried in the blueprint; the rules are engine-neutral.
- `domain.py` holds the standards, the fix table and the samples. `engine.py` runs check, model, validation, fix, re-check, and the eval. `llm.py` calls the shared gateway and refuses its offline tier.
- Rules: append-only bronze, gold built from silver, silver quality gate, PII masking policy, dimensional gold, declared grain, surrogate keys, role-based access, catalog and column-level lineage, auto-suspend and resource monitor.
- Tests: `pytest -q` covers labelled findings, fix convergence, plan validation, injection text, the API.
