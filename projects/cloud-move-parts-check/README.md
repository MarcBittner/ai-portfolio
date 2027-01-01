# Which parts of a service could really leave AWS

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloud-move-parts-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![OpenTofu](https://img.shields.io/badge/OpenTofu-1.13-FFDA18?logo=opentofu&logoColor=black)](https://opentofu.org/)
[![Flux](https://img.shields.io/badge/Flux-2.10-5468FF?logo=flux&logoColor=white)](https://fluxcd.io/)

For a team that says it could leave AWS one day: this page shows, part by part,
what would move unchanged, what needs new code, and what only one cloud offers.

**Live demo: [cloud-move-parts-check.demo.tanglement.ai](https://cloud-move-parts-check.demo.tanglement.ai)**

The service, its names and its account numbers are made up. Nothing is built on any cloud.

![Ten parts of one service, with the AWS plan and the Google Cloud plan side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-move-parts-check/docs/screenshot.png)

## Try it

1. Press **Try an AWS-only queue**. The counts change from 3, 7, 0 to 3, 6, 1. The queue is refused and the Google Cloud plan stops with OpenTofu's own error.
2. Press **Use the open queue**. The queue now reads **Moves as is** and both plans go through.
3. Press **Roll it out**. You get a commit id. Open **See what the commit changed**.
4. Press **Run 5 copies by hand**. The page shows the hand change, then git putting it back. Press **Close the tour**.
5. Press the **Sign-in** row and choose **Amazon Cognito**. It is refused. Then press **Reset sample data**.

## What it does

| Part of the page | What it does |
|---|---|
| Three counts | Parts that move as they are, need new setup code, or exist on one cloud only |
| Ten rows | Program, rollout, cluster, network, database, file store, queue, secret store, access rights, sign-in |
| A pressed row | Your choices, what OpenTofu printed, the code files, and the access rights |
| Roll it out | Commits your choices to git and applies them to a record of a cluster |
| Change it by hand | Changes copies, image or rights, then restores them from git |

## Why it is built this way

- **The plans are real.** OpenTofu runs with the AWS and Google providers while the image is built, with no cloud account. All choices are a fixed list, so every combination is planned in advance.
- **Code decides each answer.** It reads both plans, the files Flux would apply, and [a written table](src/cloudmove/table.py). The table has one test per row.
- **Alike is not the same.** Both file stores keep files for 30 days, but [S3 hides a deleted file behind a marker](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html) and [Google refuses the delete](https://docs.cloud.google.com/storage/docs/bucket-lock). The two queues differ too.
- **Rights are narrow.** The program's rights from both plans are listed. A wildcard or a basic role is refused. Tests search every plan and manifest for a password or key.
- **Git wins.** In a [recorded run](docs/flux-run.txt), real Flux put three hand changes back after 55 seconds and deleted what left git.

The recording used a real Kubernetes API server and Flux's real controllers, without nodes, so no pod ran.
`python scripts/flux_run.py --record docs/flux-run.txt --local DIR` makes such a recording; its top lines say what DIR holds.
The live page has no cluster: `flux build` renders what git holds, and the page applies it to its own record.

![The file store opened, with its difference in behavior and both plans](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-move-parts-check/docs/detail.png)

## Who runs it this way

- [OpenGitOps principles](https://opengitops.dev/): desired state is declared, versioned, pulled and continuously reconciled.
- [Flux Kustomization](https://fluxcd.io/flux/components/kustomize/kustomizations/): how Flux applies, prunes and corrects drift.
- [OpenTofu plan](https://opentofu.org/docs/cli/commands/plan/): shows proposed changes without carrying them out.

## Architecture

```mermaid
flowchart LR
  I[infra/aws and infra/gcp] -->|tofu plan at image build| P[plans.json]
  P --> V[parts.py: verdicts]
  T[table.py] --> V
  G[gitops files] -->|flux build| V
  V --> W[Web page]
  W --> C[cluster.py: git and record]
  G --> C
```

## Stack

| Layer | Choice |
|---|---|
| Infrastructure code | OpenTofu 1.13, AWS provider 6.75, Google provider 8.12 |
| Rollout | Flux 2.10, kustomize files, git |
| App | Python 3.11, FastAPI, Uvicorn, PyYAML, plain JavaScript |
| Tests | pytest on the real plans, ruff |
| Container | Docker |

## Run it

Needs Docker. The first build downloads both cloud providers.

```bash
cd projects/cloud-move-parts-check
docker build -t cloud-move-parts-check .
docker run --rm -p 8080:8080 --memory 256m cloud-move-parts-check
```

Then open http://localhost:8080. `bash scripts/ci/run-project.sh cloud-move-parts-check` from the repository
root builds the image and runs the tests on the plans it computed.

## Technical details

- **Privacy:** a random cookie keeps visitors apart. There is no text box.
- **Limits:** the page keeps the 40 most recent visitors in memory. A restart forgets them.
- **Data:** region names, sizes and the account number are placeholders. Connection addresses would differ on a real system.
- **Tests:** verdict rows, refusals, wildcards, secrets and hand changes.
- **Assumptions:** Google Cloud as the second cloud, because its provider has a counterpart for each managed part.
- **Left out:** prices, effort estimates, moving data, and the CloudNativePG operator that the open database needs.
- **Main choice:** plans computed at build time. Running OpenTofu per click was not taken, as it would put both providers in the running image.
- **Ten times the size:** plan each part as its own module, and read the part from the module name.
- **People's data:** the page holds none. The planned service would keep uploads in one US region of either cloud; the duties on them depend on what is uploaded.
