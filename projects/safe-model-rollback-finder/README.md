# Which old model version can safely go back in?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://safe-model-rollback-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![MLflow](https://img.shields.io/badge/MLflow-0194E2?logo=mlflow&logoColor=white)](https://mlflow.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A hospital's risk model is wrong tonight. An older version can load without error and still give wrong
scores, because the data around it has changed. This app finds the newest one that still scores as it
did, or says that none does.

**Live demo: [safe-model-rollback-finder-demo.tanglement.dev](https://safe-model-rollback-finder-demo.tanglement.dev)**

The hospital, its model, its patients and all figures are made up.

![The answer for one night, with the newer versions that were passed over](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/safe-model-rollback-finder/docs/screenshot.png)

## Try it

1. Press **Find the way back**. It reads "Version 8 can go back in. Versions 9, 10, 11 and 12 cannot." Version 12 loads, but 14 of its 40 stored patients get another risk: it expects creatinine, a kidney blood value, in the old unit.
2. Under **What goes back** choose **The model alone** and press again: version 9. With **The model, its feature code and its image**: version 7.
3. Choose **Night 3** and **The model and its feature code**. Version 7 is offered, and the line below admits that 2 of 1,000 patients would still get another risk.
4. Choose **Night 5** and press. It reads "No version can safely go back in." and names the fallback.

## What it does

| Part | What it does |
|---|---|
| Bad night, What goes back | Five nights and three choices: the model, plus its feature code, plus its image |
| Find the way back | One version, or none, and one reason for each newer version passed over |
| The next command | A Terraform command for the engineer. The page runs nothing |
| Record for the auditor | Who asked and when, each check and fingerprint, who approved |
| How good is this check? | The count over all 180 cases |

Feature code is the step that turns lab values into the model's inputs. The image is the packed software it ran in.

## Why it is built this way

- **Loading proves nothing.** MLflow checks input names and types, not what a number means. Each version stores 40 raw records and the risk it gave them. They run through tonight's feed, and every risk must match within 0.000001, far above rounding noise.
- **The checker is graded against a truth it never sees.** `truth.py` scores 20,000 made-up discharges with the original pieces and with those that would go back. MLflow loads 120 of 180 cases without error. Only 15 of those score as before.
- **Its misses are shown.** It lets 6 cases through wrongly: a rare heart-strain result that none of the stored records holds. Storing 200 or 1,000 records does not help here. 5,000 records catch all 6, at about 1.1 MB per version instead of 9 kB.
- **It also stops 4 cases without need.** Two for an expired approval, one for an incident mark and one for a file saved again with other bytes.
- **No least bad version.** If nothing passes, the answer is the plain discharge list and no score.

![The count over all 180 cases and what a larger stored set would catch](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/safe-model-rollback-finder/docs/detail.png)

The traps are listed in [TRAPS.md](TRAPS.md).

## Who runs it this way

These pages could not be opened from the build machine. They were checked only through search result excerpts.

- [MLflow model registry](https://mlflow.org/docs/latest/ml/model-registry/): versions, lineage and the alias champion for the serving version.
- [MLflow signatures](https://mlflow.org/docs/latest/ml/model/signatures/): inputs are validated when a model is loaded as pyfunc.
- [Rules of machine learning](https://developers.google.com/machine-learning/guides/rules-of-ml), rule 29: keep the features used at serving time to check they stay consistent.
- [SageMaker blue/green](https://docs.aws.amazon.com/sagemaker/latest/dg/deployment-guardrails-blue-green.html): after the baking period the old fleet is ended, so a later way back needs the registry.
- [ECR lifecycle policies](https://docs.aws.amazon.com/AmazonECR/latest/userguide/lifecycle_policy_examples.html): a count rule expires older images.
- [scikit-learn model persistence](https://scikit-learn.org/stable/model_persistence.html): loading with another library version is unsupported.
- [45 CFR 164.312](https://www.law.cornell.edu/cfr/text/45/164.312): audit controls that record and examine activity.

## Architecture

```mermaid
flowchart LR
  T[build.py] --> R[(MLflow registry in SQLite)]
  R --> C[checker.py]
  TF[serving.tf] --> C
  R --> G[count.py]
  C --> G
  Y[truth.py: full year] --> G
  G --> J[results.json] --> A[FastAPI] --> B[Page]
```

## Stack

| Layer | Choice |
|---|---|
| Page and API | HTML and JavaScript, Python 3.11, FastAPI, Uvicorn |
| Models | scikit-learn logistic regression, trained from fixed seeds |
| Registry | MLflow 3.19, real pyfunc loading, SQLite |
| Image rule | Terraform `aws_ecr_lifecycle_policy`, keep the last ten |
| Tests | pytest, ruff, `terraform fmt` and `validate` where available |

## Run it

Needs Docker and package downloads.

```bash
cd projects/safe-model-rollback-finder
docker build -t rollback-finder .
docker run --rm -p 8080:8080 rollback-finder
```

Open http://localhost:8080. To redo the count without Docker: `./recount.sh` (Python 3.11, about a minute after downloads).

## Technical details

- **When the checks run:** during the image build. MLflow with scikit-learn took 229 MB on import, too much for a 256 MB server, so the running app only reads the results.
- **Privacy:** no sign-in, no typed text, nothing a visitor sends is kept.
- **Limits:** one model, fixed nights, nothing deployed to a cloud.
- **Older library:** versions 1 to 8 are trained with scikit-learn 1.5.2 and loaded with 1.9.1. The warning is recorded; the stored risks decide.
- **Assumptions:** 1 mg/dL of creatinine is 88.4 micromol/L (from its molar mass, 113.12 g/mol). The fallback and approval periods are invented.
- **Left out:** drift detection, training, promoting and a real switch.
- **Main choice:** replay stored records instead of comparing declared schemas, which would not see a changed meaning.
- **At ten times the size:** replay only versions that pass the cheap checks, and store records chosen to cover rare values.
- **People's data:** real stored examples are patient data. They stay in the hospital's systems, with the same audit duties.
- **No compliance claim** is made.
