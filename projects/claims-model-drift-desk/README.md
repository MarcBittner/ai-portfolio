# claims-model-drift-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://claims-model-drift-desk-demo.tanglement.dev

![monthly monitoring screen with a broken data feed found in September](docs/screenshot.png)

A health payer runs a model that flags claims likely to be denied. Some month its numbers slip, and the team has to say why before touching it. This desk watches each month, tells apart a broken data feed, a bad model release and a real change in how claims are decided, and records who did what. All claims are invented.

## Try it

1. Press **Reset sample data**. September is selected and reads **Broken data feed**: `prior_auth` is empty on most claims.
2. Press **Retrain anyway**. You get **Refused**, and the attempt appears in the **Audit log**.
3. Press **Repair feed and rescore**. September turns **Healthy**.
4. Press **2026-10**, then **Train a challenger**. A table compares the serving model with the challenger on held-out claims. Press **Approve and serve 1.2**: you are refused, because you trained it. Type another name in **Your name** and press it again.
5. Press **2026-11**, then **Roll back to 1.0**, then **Download evidence pack** to get the finding, metrics, query and log as one document.

## Why it is built this way

- The cause decides the fix. Retraining on a broken feed would teach the model the fault, so the desk refuses it.
- Plain rules in code make the finding, from limits shown on the page. A reviewer can check every number.
- A drop in accuracy and a shift in inputs are separate signals. August's inputs move sharply while the model still holds, so it is only watched.
- The trainer cannot approve their own model, and each log entry carries a hash of the one before it.

## Technical details

- Python 3.11, FastAPI, scikit-learn logistic regression. One static page, no build step.
- Claims sit in SQLite. The empty-value check is a SQL query, shown on the page.
- Drift is the population stability index per field. Performance is AUC and recall against held-out claims from the training month.
- `sagemaker/train.py` and `sagemaker/inference.py` follow the SageMaker script-mode contract and reuse the same training code. Tests run them locally; nothing here runs on AWS.
- Tests (pytest, run in CI) cover the finding for each month, the refusals, the evidence pack, the API and both SageMaker entry points.
- Not included: sign-in, scheduled jobs, real claim formats. State is in memory, shared by visitors and reset on restart.

```sh
docker build -t claims-model-drift-desk . && docker run -p 8080:8080 claims-model-drift-desk
```
