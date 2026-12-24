# baseplate: deploy files from a plain description

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://baseplate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Developers starting a new service have to write the same setup files again and again. Here
you describe the service in a sentence, and the app writes a first set of those files for
review.

**Live demo: [baseplate.demo.tanglement.ai](https://baseplate.demo.tanglement.ai)**

All sample data is invented. The generated infrastructure files are illustrations.

![A described service and its generated files](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/baseplate/docs/main.webp)

## Try it

1. Press **Python API + Postgres**. The line under the form shows the service details that were read and the route that read them.
2. Press the file tabs to read each file, then **Download all (.zip)**.
3. Open **Service catalog**. With the **add it to the service catalog** box ticked, the new service is listed.
4. Open **Service health** and press **Run the data-quality check**. Of the 8 sample price records, 5 pass, which is below the 98% target.
5. Open **Diagnostics** and press **Compare modes** to run one description in five modes. The local mode needs Ollama on your own machine.

## Screens

The first tab, Scaffold a service, takes a description, shows the generated files and offers downloads. The other tabs are below.

| Screen | What it does |
|---|---|
| Service catalog | Lists the services on record, including generated ones you add |
| Service health | Shows four targets and checks a sample price file |
| Diagnostics | Shows which route ran and compares the modes |
| How it works | Explains the design in the app |

A generated set holds a README, a Dockerfile, Kubernetes and Argo CD files, a Terraform module call, a CI workflow and a service health file.

## How the AI is kept honest

- **The model reads four details and code writes the files.** The details are name, language, database use and web access. The files come from fixed templates. The limit: the model can read a description wrongly, so review them.
- **The name and language are cleaned.** The name is cut to 40 lower-case letters, digits and hyphens. The language ends up as `python`, `node` or `go`. The limit: in a model reply the two yes or no details are not type-checked, so the text "false" counts as yes.
- **The same details give the same files.** The templates use no clock and no chance. The limit: with a server-side model the zip can differ from the screen.
- **It works with no model.** With no key set, a word-matching parser reads the description. The limit: it can misread. "does not use any database" is read as needing one.

![The generated files for one service](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/baseplate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  B -->|local model if reachable| O[Ollama]
  A --> R[Model router]
  R --> M[Hosted model, gateway or Ollama]
  R --> P[Word-matching parser]
  A --> T[File templates]
  A --> C[In-memory catalog]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, uvicorn |
| Screen | One static HTML page with inline script |
| AI | Anthropic, OpenAI, Ollama, OpenRouter or a shared gateway |
| Reference files | Terraform, Kubernetes, Argo CD, GitHub Actions |
| Tests | pytest |

## Run it

Needs bash and Python 3.11 or newer.

```bash
cd projects/baseplate
./run.sh setup
./run.sh test
./run.sh demo
./run.sh serve
```

Then open http://127.0.0.1:8024. No key is needed.

## Technical details

- **Model routes:** in auto mode the browser first tries a local Ollama. Otherwise the server tries Anthropic, OpenAI, Ollama, OpenRouter and the gateway, skipping any not set up, then the parser. Hosted models need a key, the gateway needs `LLM_GATEWAY_URL`, and Ollama needs to be running with the model downloaded.
- **Privacy:** a description goes to each model route that is tried. The catalog is shared by all visitors, and there is no sign-in, so anyone can reset it.
- **Memory:** the catalog lives in the server process and a restart clears it.
- **Health view:** only the data-quality target has a current value, taken from the sample file. The other three targets have none.
- **Data check:** in the sample file it catches a missing payer, a rate that is not a number, a negative rate and an unknown code type. A rate of "nan" would pass.
- **Generated files:** they are a starting point. The CI workflow calls deploy and rollback scripts that are not generated. A worker with no web access still gets a two-copy deployment.
- **Known faults:** with a server-side model, a reply that is a non-empty JSON list ends in a server error.
- **Not included:** applying any Terraform or running the Kubernetes files. Treat them as unchecked.
