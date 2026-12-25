# Process to BPMN deployment desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://process-to-bpmn-deployment-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team putting process automation into a company has to turn a described process into something
that runs, then fix its links to old systems. This app drafts the workflow from plain sentences,
runs it against a simulated old system, and proposes a fix that a person approves.

**Live demo: [process-to-bpmn-deployment-desk.demo.tanglement.ai](https://process-to-bpmn-deployment-desk.demo.tanglement.ai)**

The policies, people and faults are invented.

![A claim process drawn as a diagram](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/process-to-bpmn-deployment-desk/docs/main.webp)

## Try it

1. Press **Insurance claim**. The description becomes a diagram marked "valid BPMN". The line under it shows the condition `= claim_amount > 5000`.
2. Press **Vague condition (should be rejected)**. The page says "Rejected, nothing guessed" and quotes the sentence it could not read.
3. Press **Insurance claim** again, then **For engineers** and **For business leads**. To hear it from the model, tick **use the model (shared free gateway)** and press one of them again. A tag says who wrote the text.
4. Set **Legacy fault** to "date format differs" and press **Run**. The run stops at the policy check, names the class schema_mismatch and shows a config patch.
5. Press **Approve patch**, then **Run** again. The run completes, and the Audit and Playbook boxes each hold an entry.

## What it does

| Part | What it does |
|---|---|
| Describe the process | A diagram and BPMN 2.0 XML drafted from your sentences |
| Explain it | A template or the model describes the workflow for an engineer or a business lead |
| Run a case | A choice of small or large claim, and of four faults |
| Diagnosis | Text rules name a class of failure from the run log |
| Audit and Playbook | The decisions made in this session and the lesson from each approved patch |
| Eval | 5 generation checks and 14 labelled incident logs, scored per class |

## How the AI is kept honest

- **Code decides and the model writes text.** The parser, diagram check, runner, classifier and patches are plain code. Limit: an accepted model explanation is the model's own wording.
- **The model's digits are compared with the facts.** A mismatch shows the template instead. Limit: the match is rough, so wrong names, wrong order and some wrong numbers pass.
- **A patch waits for a person.** It changes the connector only after **Approve patch**. Limit: **Reset connector config** also clears the Audit and Playbook boxes.
- **An "If" sentence with no comparison is refused.** It needs a word such as over or under, then a number, and the same holds for "When". Limit: the reading is loose. Extra words are absorbed into a name, "over 5,000" is read as over 5, and other phrasings are read as ordinary steps.

![A failed run with its diagnosis and proposed patch](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/process-to-bpmn-deployment-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  T[Plain sentences] --> P[Rule parser]
  P --> B[BPMN graph, checks, XML and diagram]
  B --> R[Token runner]
  R <--> L[Simulated policy system]
  R -->|incident log| D[Text rules and patch]
  D --> A[Person approves or rejects]
  A --> C[Connector config]
  C --> R
  B -.-> N[Template or model text]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or later, FastAPI |
| Workflow | BPMN 2.0 XML with `zeebe:taskDefinition`, written by the app |
| Model | Optional, through an OpenAI-compatible gateway set by `LLM_GATEWAY_URL` |
| Page | One HTML file, state held in server memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn bpmndesk.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` first to enable the model.

## Technical details

- **Diagram checks:** one start, an end, each element reachable with a way out, conditions on gateways and job types on service tasks.
- **What is simulated:** only steps the parser marks as calls to an old system reach the simulator. Steps the parser marks as notification or AI agent are logged as done, and user tasks are approved automatically.
- **Sample limits:** the two run cases carry a policy id and a claim amount. The support triage sample stops at its gateway because no case has a risk score.
- **Faults:** date format differs, error hidden in HTTP 200, slow responses and expired token.
- **Eval:** the incident examples were written for these rules, so a full score does not show how new logs would fare.
- **Privacy:** there is no sign-in. Each page load gets a random session, and up to 300 are kept in memory.
- **Not included:** a connection to a Camunda cluster. The XML has not been tried in a modeler here.
