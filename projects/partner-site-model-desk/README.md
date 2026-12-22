# partner-site-model-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://partner-site-model-desk-demo.tanglement.dev

![jobs, results review, a blocked post-trained model and the job receipts](docs/screenshot.png)

A drug discovery team wants to use a vendor's models without sending its own data out. So the models run at the partner's site, the partner's scientists judge the results there, and the model learns from those judgements there. This demo is the desk for that work, and it stops a retrained model from going live if it got worse for any one discovery engine. All jobs, candidates and reviews are invented.

## Try it
1. Press **Run next job**. A queued job completes and its candidates appear under **Results review**.
2. Press **Accept** or **Reject** on a few rows, or **Fill in sample reviews** for all of them.
3. In **Train on** choose **Cryptic pockets only**, then press **Post-train candidate**. The candidate is blocked: it got better at pockets and worse at nucleic acids.
4. Choose **all engines** and press **Post-train candidate** again. It passes. Press **Promote candidate**: you are refused. Change **Acting as** to **Partner approver** and press it again. The live model becomes v2.
5. Change **Acting as** to **Vendor support**: the results are hidden and only the receipts remain. Press **Verify audit log**, then **Tamper with a record**, then **Verify audit log** again. It reports the broken entry.

## Why it is built this way
- The check is per engine, not an average. An average can rise while one team's results quietly get worse.
- Training starts from the live model and is scored on held-out rows it never saw.
- Promotion needs a different role from training, so nobody ships their own model alone.
- Only a receipt leaves the site: job, engine, model version, row count, GPU minutes and a digest of the results. The digest lets both sides confirm later which results they are talking about.

## Technical details
- Python 3.11 and FastAPI (`/docs`), one plain HTML page, state in memory.
- The model is a four-weight ranking head trained by gradient descent in plain Python. It stands in for a large model; the training and the check are real, the features and scientists' judgements are generated.
- The audit log is a SHA-256 hash chain. It detects edits to entries; it does not protect against someone rewriting the whole chain.
- Tests (pytest, run in CI) cover the promotion check, role refusals, what a receipt may contain, and audit tampering.
- Not included: real engines, chemistry or biology, GPUs (GPU minutes are invented), sign-in (the role picker stands in for it), storage.

```sh
docker build -t partner-site-model-desk . && docker run -p 8080:8080 partner-site-model-desk
```
