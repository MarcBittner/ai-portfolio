# Proof of security controls in three environments

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://restricted-network-control-evidence.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security reviewer asks how a protection works, and the team has to prove it for a
commercial cloud, a government cloud and a network with no way out. This demo writes the
setup files for all three, checks them, and points at the lines that answer.

**Live demo: [restricted-network-control-evidence.demo.tanglement.ai](https://restricted-network-control-evidence.demo.tanglement.ai)**

The app is invented. The files are checked, not applied to a cluster.

![The isolated environment with its control report and cited lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/restricted-network-control-evidence/docs/main.webp)

## Try it

1. The page opens on **Isolated, impact level 5**. Every control shows MET, with file names and line numbers under it.
2. Press **any address on the internet**. The answer is Denied. Press **Commercial cloud**, then **an approved outside API, through the gateway**. The answer is Allowed.
3. Press the change that ends in **allow all outbound HTTPS**. The verdict says the deployment is blocked and SC-7 is not met. Press **any address on the internet** again: now it is Allowed.
4. Try the changes about the **newest image from a public registry**, the **password in the deployment** and granting **everything**. Each one fails one control.
5. Press **Ask** under any control. You get a short answer for a reviewer.

## What it does

| Part | What it does |
|---|---|
| Stand up an environment | Picks one of the three environments |
| Let an agent propose a risky change | Applies one of four prepared changes to the files and shows the verdict |
| Try a connection from the app | Reads the network policy files and says Allowed or Denied |
| Control evidence report | Shows each control as met or not, with cited lines and an Ask button |
| Generated files | Shows the files that were checked |

## How the AI is kept honest

- **The verdict comes from the files.** Code reads the rendered YAML, cites line numbers and shows a fingerprint of those files. No model takes part in the verdict.
- **A failed control marks the deployment blocked.** Each prepared change fails one control in all three environments. The checks are written for these files: a rule opening traffic to all namespaces would pass, and so would a password stored as DB_PASS.
- **A syntax error fails closed.** A YAML syntax error in a file fails all six controls. A missing file is a weaker case: without the deployment file, the report still allows the deployment.
- **The model only words the answer.** Its reply is replaced by a template if it has a run of digits that appears nowhere in the facts. For a failed control it must also use words such as "not met" or "blocked". Both tests can be fooled, for example by a number written as a word.

![A risky change blocked, with the failed control and its lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/restricted-network-control-evidence/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Render files for one environment]
  R --> X[Prepared change, if picked]
  X --> C[Six control checks]
  X --> N[Connection test]
  C --> Q[Answer: template or model]
  Q -->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Files | PyYAML writes and reads the cluster, secret and Argo CD files |
| Page | One static HTML file with its own script |
| AI | An optional gateway with a `/v1/chat/completions` route, set by `LLM_GATEWAY_URL` |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. A model is optional. Without `LLM_GATEWAY_URL` a template writes the answers and the page says so.

```bash
pip install -e ".[dev]"
python -m pytest -q
uvicorn ncevidence.api:app --port 8080   # http://127.0.0.1:8080
```

The request to the gateway carries no key and no model name.

## Technical details

- **Privacy:** there is no login and no text box. When a model is asked, what goes to the gateway includes the question, environment, control, status, description and problems, plus the visitor address from the request.
- **The files:** namespace, deployment, network policies, service account and role, external secret and an Argo CD application.
- **Between environments** the differences include registry, outbound traffic, secret store and key path, who starts a sync, number of replicas and the names that carry the environment.
- **The controls:** boundary protection, least privilege, image integrity, secret handling, change control and upgrade without downtime.
- **Connection test:** it reads only the outbound rules, matching port, protocol, namespace and the open address range. It does not test a live network.
- **Model limits:** the call sets a 40 second network timeout. The call asks for at most 110 tokens. A reply longer than 700 characters, after trimming spaces, is dropped.
- **Errors:** a gateway that answers in an unexpected shape can cause an error instead of the template.
- **Data:** image digests are made from the app's name and version and the image's name, not from real images.
- **Not included:** nothing is deployed, and six checks are a sample, not an authorization package.
