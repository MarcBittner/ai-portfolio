# Home Care Model Switch

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://home-care-model-switch-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A cheaper AI model can look nearly as good as the live one on average and still miss a hospice patient's morphine.
For the head of AI at a home health and hospice software company, this app decides group by group which patients the
cheaper model may serve, and which test cases the nurses should read next to settle the open ones.

**Live demo: [home-care-model-switch-demo.tanglement.dev](https://home-care-model-switch-demo.tanglement.dev)**

All patients, notes, calls, prices and test results are invented.

![The average next to the call for each patient group](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/home-care-model-switch/docs/screenshot.png)

## Try it

1. Read the top box. **If you go by the average**, the cheaper models look close and save money. Group by group, one group can switch and one must go to a nurse now.
2. Set **Nurse hours** to 21. A third group fits into the week. Set it back to 20 and it has to wait.
3. Press **Bring in this week's reads**. Home health summaries come back clean and switch. In hospice the nurses find 3 critical errors that the automatic judge had passed, so hospice stays on the live model.
4. Press **Open** beside hospice. The source note, both outputs and both verdicts stand side by side. **Take back the last reads** returns to the start of the week.
5. Press **Write the council note**. The line above the note says whether a model or fixed rules wrote it.

## What it does

| Part | What it does |
|---|---|
| What the nurses should read this week | Picks the groups worth finishing within the hours, with a reading list |
| The call for each patient group | Switch, keep reading, stay on the live model, or hand to a nurse, with the reason |
| Next to read | Lets you record a nurse's verdict on a case and see the call move |
| Note for the clinical council | Turns the calls into a short text |
| Change the rules | Error limits, speed, cost of a nurse hour, vendor agreement |
| Use your own results | Takes your own test table and gives the same calls |

## How the AI is kept honest

- **Only nurse reads can clear a model.** The automatic judge is counted against the nurses and missed half of the critical errors they confirmed in the sample. A case it flags must be read, and a flag the nurse clears is not proof, because the judge picked that case and not chance. The limit: nurses can be wrong too, and the app does not check them.
- **The error limit decides, not the score.** An exact binomial bound must rule out more critical errors than the limit. At 2 in 100 that takes 149 clean reads, or 236 with one error among them. Reading in batches raises the chance of a lucky pass above 5%, and each group shows by how much.
- **Cheaper has to stay cheaper.** Extra small edits are priced in nurse time. Dictated notes would cut the model bill and cost more in fixing, so the app does not ask for reads there. The edit rate comes from the judge where no nurse has read.
- **The model words the note, code checks it.** Each group must be there with its own call, and each figure must appear in the facts of that group. Otherwise the fixed text is shown with the reason. The limit: it does not see a wrong sentence without a new figure, so a person must read the note first.

![Three errors in hospice summaries that the automatic judge had passed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/home-care-model-switch/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser keeps settings and reads] -->|POST /api/board| A[FastAPI]
  A --> R[rules.py: bounds, calls, reading plan]
  S[sample.py or pasted table] --> R
  A -->|POST /api/note| N[note.py]
  N -->|optional| M[Chat completions endpoint]
  M --> C[Check of calls and figures] --> B
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic |
| Page | JavaScript, HTML and CSS without a build step |
| AI | Chat completions address in `LLM_GATEWAY_URL`, optional |
| Tests | pytest |

## Run it

Needs Python 3.11.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn modelswitch.main:app --port 8080
```

## Technical details

- **Privacy:** the server keeps no visitor data. Settings, reads and pasted tables stay in the browser and travel with each request.
- **Quality rule:** both models answer the same cases. The lower 95% bound of the paired difference must stay within the allowed drop.
- **Reading plan:** an exact search over groups.
- **Errors a month:** the rate the nurses found times the monthly cases. A group without one counts as 0, so the page also shows what the reads cannot rule out.
- **Hand to a nurse:** used when even the lower bound of the live model's error rate is above the limit and the new model is not cleared.
- **Limits:** 5,000 cases, 30 groups and 2 MB for a pasted table. Verdicts are `ok`, `minor` or `critical`.
- **Model settings:** `LLM_MODEL` and `LLM_API_KEY` are optional. After 30 silent seconds the fixed text is shown.
- **Not included:** sign-in, blind reading, live traffic, drift monitoring, and correction for deciding nine groups at once.
