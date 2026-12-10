# radiology-report-oncall-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A radiologist is waiting for an AI-written impression and it has not arrived. This is the desk the on-call infrastructure engineer would use: it follows a study from the hospital's HL7 message to a GPU model on Kubernetes and back, names a cause only when the evidence proves it, waits for a person before changing anything, and writes the blameless review.

**Live:** https://radiology-report-oncall-desk.demo.tanglement.ai. All data is synthetic and nothing real is touched.

## Try it in three minutes

1. **INC-1** is already open: impressions are minutes late. The trace shows the time is spent waiting in the queue, not in the model. The cause is a node upgrade that took away GPUs, so the fix is to pause the upgrade, not to roll back the model.
2. Press **Approve and run** with the name box empty: refused. Type a name and approve: it runs, simulated.
3. Under **Blameless review**, press **Try a bad draft**. It is blocked for naming a patient, blaming a person, inventing a figure and having no owner. **Ask the model to draft it** puts a model's text through the same checks.
4. Pick **INC-5**. No explanation passes all its checks, so the desk says it cannot tell and changes nothing.
5. **Alert strategy** replays one day twice. Paging on causes wakes someone 19 times, 17 of them for nothing, and still misses one real incident. Paging on the report time target wakes someone 3 times and catches all 3, two minutes later on average.

## Why it is built this way

- **Page on what the radiologist feels.** CPU spikes and single restarts are not emergencies; late reports are.
- **Trace across the whole path.** In radiology the slow part is often outside the model: an interface engine upgrade at one hospital, or a receiving system that has stopped acknowledging.
- **Code decides, the model writes.** Causes and actions come from tested rules. A model only words the review, and code can reject it.
- **Patient data stays out.** Identifiers are removed from the HL7 message before it is logged, and the model is given incident facts only.

## Technical details

- Python 3.11, FastAPI, one static page. No database.
- `incidents.py` synthetic pages, per-hop spans (OpenTelemetry-style names) and timelines. `diagnose.py` hypotheses, each a list of checks that must all pass. `review.py` HL7 redaction, review template and the five filing rules. `alerts.py` the day replay and Prometheus multi-window burn-rate rules.
- Model calls go through the shared `llm-gateway` (`LLM_GATEWAY_URL`). With no gateway, or when it is busy, the built-in template is used and the page says so.
- The identifier and blame checks are pattern lists for this synthetic data. They show where such a gate sits; they are not a de-identification system.

```bash
pip install -e '.[dev]'
pytest -q
python -m radoncall.evaluate        # labelled cases; non-zero exit if any fail
uvicorn radoncall.api:app --app-dir src --port 8080
```
