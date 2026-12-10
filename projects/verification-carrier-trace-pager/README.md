# Verification carrier trace pager

A phone-based identity check calls a mobile carrier on every request. When checks start failing, the on-call engineer needs to know two things fast: is this worth waking someone for, and is it the carrier or us? This page answers both from the error budget and the traces, and only allows the fix the traces support. All carriers and traffic are invented.

Live: https://verification-carrier-trace-pager.demo.tanglement.ai

## Try it (about three minutes)

1. The page opens on **One carrier timing out**. Only Carrier Coast is over the paging threshold, and the trace outlines the call to it, even though its status page says all is well.
2. Press **Ask the model**. Its answer is accepted only if the trace it cites shows the hop it names. The page says which model tier answered, or that none did.
3. Open **Our own deploy broke it** and press the carrier failover button. It is refused: the failures start in our own scoring service, whatever the support ticket says.
4. Open **Every carrier at once**. The requests never leave the network, so the fix is on the outbound gateway.
5. Open **Three-minute blip** (nobody is paged) and **Slow leak on one carrier** (a ticket, not a page).
6. Press **Run the eval**, then **Show the alert rules**.

## Why it is built this way

- **Page on budget burn, per carrier.** A long and a short window have to agree, so a brief spike stays quiet. Splitting by carrier stops a healthy majority from hiding one broken route.
- **The trace says where.** The deepest failed span is where the trouble started; everything above it only passed the error up.
- **Code decides, the model comments.** A model is handy for reading a trace and a messy note. It never decides who is paged or which fix runs.
- **A wrong failover costs money and hides the real fault**, so it is refused when the carrier is not the cause.

## Run it

```bash
pip install -e ".[dev]"
uvicorn carriertrace.api:app --reload          # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn carriertrace.api:app   # with a model
python -m carriertrace.evaluate                # scores, exit 1 on regression
pytest -q
```

## Technical details

- Python 3.11 and FastAPI, one static page, no database.
- Objective: 99.9% of checks succeed in under 1.5 seconds. Alerting is multiwindow burn rate (1h/5m at 14.4x, 6h/30m at 6x, 3d/6h at 1x for tickets).
- The page evaluates those windows in Python over a deterministic traffic model. `/api/rules.yaml` gives the matching Prometheus rules; no Prometheus server runs in this demo.
- Traces are generated in an OpenTelemetry-like shape (trace id, parent span, status, attributes): API, carrier adapter, outbound gateway, carrier, risk score, token store. They are not collected by an OpenTelemetry SDK.
- Attribution groups bad traces by the span where they started and needs a clear majority before it names a cause.
- The model is reached through a shared gateway (`LLM_GATEWAY_URL`). Without it every verdict still works.
