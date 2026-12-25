# Signed image release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://signed-image-release-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![cryptography](https://img.shields.io/badge/cryptography-ECDSA-4B5563)](https://cryptography.io/)

You ship a product as a container image that customers run themselves. For each update someone
has to decide whether to publish it, whether the customer can trust what arrived, why a build
failed, and which old images are safe to delete. This app walks those four decisions.

**Live demo: [signed-image-release-desk.demo.tanglement.ai](https://signed-image-release-desk.demo.tanglement.ai)**

The product, its registry, the customer sites and the advisories are invented.

![A release blocked because two builds of the same source differ](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/signed-image-release-desk/docs/main.webp)

## Try it

1. Open the page. A bug fix release has already run: built for two CPU types, built twice with the same bytes, checked and signed.
2. Choose **2. Build that is not reproducible** and press **Run release**. It is not published, and a table lists the six layers that differ.
3. Choose **3. Unsafe Dockerfile and an old library** and run it. Lint findings and two library advisories appear, one of them critical.
4. In the delivery section press **Deliver the release**, then **Swap a layer** and **Move the tag**. The first is admitted and the other two are refused, with the failing check shown. This section always delivers the clean release, whatever you ran above.
5. Press **Triage this failure**, then **Plan the cleanup**. The first gives a cause and a next action, and says whether a model or the rules answered. The second deletes 9 manifests and keeps 18.

## What it does

- **Release.** Builds amd64 and arm64 twice, lints the Dockerfile, matches packages against a made-up advisory list, and signs if the three gates pass.
- **Delivery check at the customer site.** Verifies the signature and, if that passes, the image it names, the builder and the blob hashes.
- **A build failed: ask the model.** Sorts a build log into a cause, with a fixed next action.
- **Registry retention.** A dry run of what to delete, compared with the common rule of expiring untagged images.
- **Evaluation.** Scores the pattern rules on eleven labelled logs.

## How the AI is kept honest

A model reads failed build logs. Publishing, delivery and deletion are decided by ordinary code.

- **A named cause needs quoted text from the log.** Some badly shaped model replies cause a server error. The limit: the answer "unknown" needs no quote, and a real line can still be read wrongly.
- **The next action comes from a fixed list.** The model's own suggestion is shown apart, labelled as unchecked.
- **A disagreement with the pattern rules is shown.** When both name a cause and they differ, the page says to check before acting.
- **Retention keeps what customer sites run.** The image a site runs is kept, with its per-CPU images. The list of sites is written into the code, so a real registry would have to report it.

![The customer site refusing a swapped layer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/signed-image-release-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[One static page] --> A[FastAPI app]
  A --> O[Image builder]
  O --> G[Lint, repeat build and advisory gates]
  G --> S[Sign and verify]
  A --> R[Retention plan]
  A --> T[Triage checks]
  T -.->|optional| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn, one static HTML page |
| Images | OCI layers, configs, manifests and an index written in Python |
| Signing | ECDSA P-256 from the cryptography library, DSSE envelope |
| AI | Optional model behind a model gateway |
| Tests | pytest and Ruff |

## Run it

Needs Python 3.11 or newer. From the project folder:

```bash
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open http://127.0.0.1:8040. Set `LLM_GATEWAY_URL` to use a model. Without it, triage uses pattern rules and says so.

## Technical details

- **Images:** the builder writes real image bytes and hashes them. There is no Docker daemon, no build step is executed, and the files inside the layers are small synthetic ones.
- **Repeatability:** a fixed timestamp, sorted entries and a fixed gzip header. The second scenario builds without the fixed timestamps, on purpose.
- **Signing:** similar in shape to Cosign, but it is not Cosign: no transparency log and no keyless identity. The key is made when the app starts and is lost on restart.
- **Retention:** keeps the newest releases (3 by default), images that a site runs, and development builds up to 14 days old. **Approve this plan** only records a note in the page.
- **Privacy:** if a gateway is set, the app sends it the last 1,800 characters of the log you submit and an address for the visitor as an identifier. Do not paste secrets.
- **Evaluation:** the rules were written for eight of the logs. The last three are worded so the rules miss them, and they do not count toward the pass. The page's evaluation runs the rules and not the model.
- **Tests:** they cover the reproducible build, signature and tamper checks, the lint and advisory gates, retention and triage validation.
