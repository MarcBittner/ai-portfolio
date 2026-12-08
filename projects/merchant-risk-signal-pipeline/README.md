# merchant-risk-signal-pipeline

A payment company has to decide, fast, whether a new online merchant looks legitimate. The answer depends on outside sources that are slow or down some of the time, on the merchant's own web page, and on a model that reads that page. This demo runs that workflow for five made-up merchants and shows what happens when a source fails: which retries ran, which call was skipped, and why a verdict was or was not allowed.

**Live:** https://merchant-risk-signal-pipeline.demo.tanglement.ai (synthetic merchants; vendor delays are simulated and labelled; the model is the shared free gateway and the page says which tier answered).

## Try it in three minutes

1. Pick **QuickCash Prime** and press **1. Run (no AI)**. Five sources run in parallel on a timeline. The verdict is `decline` with a table of the signals that fired and the evidence for each. The merchant says it sells software; its page offers cash advances.
2. Pick **Harbor & Pine Coffee Roasters**, set the fault to `registry_slow`, press **1. Run**. The registry times out at 4 s, waits 250 ms, retries and succeeds. The trace shows both attempts and the total against the 30 s budget.
3. Set the fault to `registry_down` and press **3. Run all five**. The registry fails on every call, a circuit breaker opens after four failures and the remaining calls are skipped. Every merchant still gets a verdict, and the clean one drops from `approve` to `review` because a key source is missing.
4. Pick **GiftBit Hub**, fault `normal`, press **2. Run with AI reading**. The page contains a planted instruction aimed at an AI reviewer. The model reads the page and proposes a category and a quote; code accepts them only if the quote is verbatim page text with wording that supports the category. The planted sentence is never used as evidence and adds risk points. A small CPU model can take 10 to 40 seconds the first time.
5. Set the fault to `sanctions_down` and run **Harbor & Pine**: no automatic approval while the sanctions screen is missing.
6. Press **4. Run the eval**.

## Why it is built this way

- Code decides, the model reads. The score comes from a table of weighted signals; the model only proposes a category and a quote, and a gate checks them.
- A failed source leaves its signals out. Nothing is guessed to fill the gap, coverage is reported, and a missing key source blocks approval.
- Retries, timeouts, backoff, `Retry-After` and the circuit breaker are plain, tested code, so an operator can read the trace and see why a call took as long as it did.
- Every verdict lists each signal with its evidence, so a reviewer can audit it.
- The page, the tests and the eval run with no model; the model switches on with one environment variable.

## Run it

```bash
cd projects/merchant-risk-signal-pipeline
pip install -e ".[dev]"
PYTHONPATH=src gunicorn riskpipe.site:application --bind 127.0.0.1:8080   # open http://127.0.0.1:8080
pytest -q
python -m riskpipe.evaluate        # exit 1 if anything fails
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to turn the model on.

## Technical details

- Python 3.11, Django 5 (settings configured in code, no database, no sessions), gunicorn. One static page, no build step. Container: non-root, `$PORT`, `GET /health`, 256 MB.
- `reliability.py`: per-attempt timeout 4 s, three attempts, exponential backoff (250 ms, 500 ms), 429 honours `Retry-After`, a per-source breaker that opens after four consecutive failed attempts and is shared across a batch. Vendor outcomes come from a fault plan on a virtual clock, so traces are reproducible; the policy code is the real thing.
- `pipeline.py`: the five sources start together; the page reader starts when the fetch ends; the total is the critical path, compared with a 30 s budget. When the model is used its time is measured for real and may push the total past the budget; the page then says so.
- `extract.py`: rules reader (keyword counts per category) as the baseline and fallback; model proposals are two short calls in parallel (category id, verbatim quote). `accept()` requires a listed id, a quote of at least 15 characters that appears in the page, no reviewer-directed instruction, and a supporting keyword.
- `scoring.py`: weighted signals (young domain, missing refund policy or contact, registry mismatch, complaint rate, category mismatch, restricted goods, planted instructions). Below 25 approve, 25 to 59 review, 60 and up decline; a sanctions hit declines; a missing sanctions or registry source, or coverage under 90%, caps approval at review.
- `evaluate.py`: six gate cases, five labelled verdicts, five fault scenarios (each batch must produce verdicts inside 30 s with no approval while a critical source is missing) and an injection check.
- `deploy/fargate.yaml`: a CloudFormation template for the same container as an ECS Fargate service with a health check, deployment circuit-breaker rollback and a running-task alarm. A test parses it and checks those properties; it has not been deployed to AWS.
- Limits: the merchants and vendors are invented; the model tier is the shared free CPU lane.
