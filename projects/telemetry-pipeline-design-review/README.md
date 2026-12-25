# Telemetry pipeline design review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://telemetry-pipeline-design-review-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

An architect for a shared log and metrics platform reviews designs from several engineering
orgs, some drafted by AI agents. This desk reads one record per design, lists what is missing
before release, and refuses one-person sign-off on a wide release.

**Live demo: [telemetry-pipeline-design-review-demo.tanglement.ai](https://telemetry-pipeline-design-review-demo.tanglement.ai)**

The platform and the designs are invented.

![Ranked problems found in the sample designs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/telemetry-pipeline-design-review/docs/main.webp)

## Try it

1. Press **Analyze the sample**. Eleven problems appear, ranked by priority. Press **Explain** on a card to get a short explanation of the finding.
2. On the card for the AI-drafted design that no person reviewed, type a name in **approver name** and press **Approve**. Wait for the card to read approved, then press **Apply (simulated)**. The card disappears.
3. On the per-tenant topic migration, press **Approve** under the release without sign-off. It is blocked, because five orgs are affected and the committee decides.
4. Choose **Edge cases: exact limits, committee threshold** and press **Analyze the sample**. There, the release without sign-off that touches four orgs is already a committee matter.
5. Open **Eval** to see precision and recall for each rule against hand-written answer keys.

## Screens

| Screen | What it does |
|---|---|
| Findings | Problems by priority, with a fix and the Explain, Approve, Apply and Reject buttons |
| Data | The design records being reviewed |
| Audit | Approve, reject and apply actions, chained by hashes |
| Eval | Precision and recall for each rule, and how many fixes pass a second check |
| Bring your data | Takes your own JSON list of records |

## How the AI is kept honest

- **Code finds the problems, and the model is only asked to explain one.** The limit: the explanation can be vague or wrong in words.
- **Digit groups in a reply are compared with the text sent to the model, and a new one brings in a template.** The limit: that text includes names such as k8s, and number words are not checked.
- **Apply is refused until the finding is approved.** The limit: the approver name is typed and not verified, and apply changes a copy held for your session.
- **Approve is refused on a sign-off finding when the change touches four or more orgs.** The limit: other findings on that design can still be approved, and two pasted records with one name can get round it.

![A blocked approval for a change affecting five orgs](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/telemetry-pipeline-design-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[One page] --> A[FastAPI]
  A --> R[Seven rules]
  A --> S[(Session in memory)]
  S --> L[Hash chained audit]
  A -->|Explain| G[Model gateway]
  G --> C[Number check] --> A
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and Pydantic |
| Front end | One page of plain HTML with its own script |
| AI | A model behind a gateway, only when Explain is pressed |
| Data | Sample designs written into the code |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer. Run from the project folder, inside a virtual environment.

```bash
pip install -e ".[dev]"
pytest -q
python -m ruff check src tests
python -m tpreview.evaluate
uvicorn tpreview.api:app --port 8030
```

Then open port 8030 on your own machine. Set `LLM_GATEWAY_URL` to get model explanations. Without it a template is shown. The evaluate command rewrites `eval-report.md`.

## Technical details

- **Rules:** a stack chosen after too few options, no targets, tenant data without isolation, an unreviewed AI draft, and release ready without sign-off, Git delivery or a rollback plan.
- **Limits:** three options compared is enough, and an unsigned release touching four or more orgs goes to the committee.
- **Fix check:** before an apply, the changed list is run through the rules again. It must clear the finding and add none.
- **Privacy:** there is no sign-in. A model request holds the finding and its design name. Pasted data is kept in server memory.
- **Input:** pasted field values are not properly type checked.
- **Not included:** a real committee step, applying changes to real systems and permanent storage.
