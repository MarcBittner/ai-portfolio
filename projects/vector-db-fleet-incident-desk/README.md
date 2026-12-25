# Fleet Incident Desk for a Vector Database Service

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vector-db-fleet-incident-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

One fault can set off dozens of alarms at once, and the on-call engineer has to work out
how many real problems there are. This app groups them into incidents, names the failing
part, counts the affected customers and drafts the write-up.

**Live demo: [vector-db-fleet-incident-desk.demo.tanglement.ai](https://vector-db-fleet-incident-desk.demo.tanglement.ai)**

All data is invented.

![An alert storm grouped into two incidents and two suppressed warnings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vector-db-fleet-incident-desk/docs/main.webp)

## Try it

1. Pick the first storm, about object-store throttling. Its 25 alerts become 2 incidents and 2 suppressed warnings. Grouping by cluster alone would have opened 8.
2. Press **Open** on the first incident. You see the root component, tenants affected, error-budget burn, log templates, changes checked, proposed steps and a draft write-up.
3. Still on that incident, press **Ask the model to narrate**. On the live site the page names the model tier, or says why it used the built-in text.
4. Type `kubectl delete namespace milvus` into the empty box and press **Submit to the gate**. It answers "blocked".

## What it does

| Part | What it does |
|---|---|
| Pick an alert storm | Four guided storms as buttons, and a list of all eight |
| Alerts become incidents | Cause, root component, clusters, tenants and the paging verdict |
| Root component and blast radius | The named root and how many tenants and clusters it touches |
| Error budget | Burn rates over four windows |
| Log templates | Lines with numbers masked and counted; known harmless ones greyed |
| Analyze | A short narrative, changes checked, proposed steps and a draft write-up |
| Audit trail | Commands up to 300 characters, with results |

## How the AI is kept honest

- **Code decides, the model only words the summary.** Grouping, root component, tenant counts and burn rates are computed before any model call. The limit: a model command that passes the gate can be added to the proposed steps, marked as model suggested.

- **A made-up reference gets the answer rejected.** The model must cite an alert id like `[a1]` or a log template id like `[t1]`. If it cites none in that form, or one the incident does not have, the built-in text is shown with the reason. The limit: it checks ids written in exactly that form, not whether the line supports the sentence.

- **Nothing is executed.** An approval records a dry run in the audit trail. A command must match a short allow-list. Lowercase delete, destroy, drain or cordon as a separate word, `--replicas=0`, and semicolons, pipes, ampersands, dollar signs, backquotes or angle brackets are refused. The limit: `terraform plan` with a -destroy flag passes.


![The gate blocking a destructive command beside the proposed steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vector-db-fleet-incident-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[Alerts] --> G[Group per cluster, classify by log signatures]
  B[Log lines] --> R[Redact secrets and emails]
  R --> G
  G --> M[Merge clusters that share a cause]
  M --> D[Root, blast radius, burn rate, changes, draft]
  D --> P[Page]
  D -.alert names and templates.-> L[Model gateway]
  L --> V[Check ids and commands]
  V --> P
  P --> K[Command gate] --> U[Audit trail in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, uvicorn |
| Storage | None; the audit trail lives in memory |
| Model | Optional OpenAI-style gateway set by `LLM_GATEWAY_URL` |

## Run it

Needs Python 3.11+.

```bash
./run.sh setup
PYTHON=.venv/bin/python ./run.sh serve   # http://127.0.0.1:8041
PYTHON=.venv/bin/python ./run.sh eval    # offline regression gate
./run.sh test                            # lint and tests
```


## Technical details

- **Grouping.** Alerts on one cluster are chained when each follows the last within 10 minutes. A group takes the cause whose log signature matches most lines; a tie names no cause. Groups on different clusters merge only for two causes shared by design: object-store throttling in the same cloud and region, and bad rollouts whose release labels match. Their starts must be within 10 minutes, and such links chain.
- **Suppression.** A lone warning with no dominant failure signature is suppressed.
- **Data.** 19 clusters on three clouds and 8 seeded storms. They were written alongside the rules, so a full eval score shows the pipeline holds its contract, not that it works on real clusters.
- **Privacy.** From log lines the app removes JWT-style tokens, email addresses with a dotted domain, and, up to the first space, values after `password=`, `secret=`, `token=` or an API key name; longer names such as db_password are missed. The model receives the likely cause, counts, cluster, component and alert names and log templates.  Your IP address goes to the gateway.
- **Limits.** The audit trail keeps 200 rows until restart. No sign-in.
- **Not included.** No live Prometheus, Kubernetes or Terraform.
