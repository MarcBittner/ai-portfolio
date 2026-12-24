# Staff AI workflow studio

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://staff-ai-workflow-studio-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

For the person who helps a national office and its campus sites start using AI well. Take one team's everyday task, decide which steps AI may draft and which stay with people, try the drafting step safely, and answer a colleague who has doubts.

**Live: [staff-ai-workflow-studio-demo.tanglement.dev](https://staff-ai-workflow-studio-demo.tanglement.dev)**

All teams, people and figures are invented.

![A redesigned student follow-up workflow with hours before and after](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/staff-ai-workflow-studio/docs/studio.webp)

## Try it

1. The page opens on **Student Engagement: Follow up after student coffee chats**. The table says who does each step and why, with hours a month before and after.
2. Press **Development: Write a funder progress report**, then tick **The platform is approved for donor data**. The gift history step moves from a person to a template.
3. Press **Add to the shared playbook**, then **Download playbook page**. You get a one page plan another team can copy.
4. Under step 3, press **Draft the follow-up**. **What the model saw** shows the note with the name, email and phone number masked.
5. Press **Add a sensitive detail**, then **Draft the follow-up** again. The note is not sent. Then press **Draft a reply that takes it seriously** and read the four checks.

## What it does

| Part | What it does |
|---|---|
| Team and workflow | Four tasks from engagement, fundraising, evaluation and operations |
| Redesigned workflow | Puts each step in one of four groups and estimates the monthly hours |
| Responsible use check | Privacy, bias and accuracy, transparency and environmental footprint |
| Shared playbook | A list kept in your browser and a downloadable page |
| Drafting step | Masks personal details, holds back sensitive notes, drafts a message |
| Hesitant colleague | Drafts a reply and checks it before showing it |

## How the AI is kept honest

- **Written rules sort the steps, not the model.** The rules are a short function a team can read and argue with. They know only the data class and step type someone has labelled.
- **Personal details are masked before the model is asked.** Emails, phone numbers and names after phrases such as "Coffee with" are replaced. A name written another way gets through, so a person still has to look.
- **A sensitive note is held back.** A word list catches health, loss, conduct and confidence. It misses anything phrased without those words.
- **A weak answer is replaced.** A model reply that dismisses the worry, makes a promise or leaves the colleague no say is swapped for a written one, and so is a draft that does not greet the student or that adds a number the note does not have. The page says so. The checks match words, not meaning.
- **The page says who answered.** Each draft is labelled with the model tier, or says that fixed text was used.

![The drafting step showing the masked note and the draft](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/staff-ai-workflow-studio/docs/drafting.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Written rules]
  A --> M[Mask and hold back]
  M --> G[Model gateway]
  G --> C[Reply checks]
  C --> B
  B --> P[Playbook in browser storage]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic |
| Page | One static HTML page with plain JavaScript |
| Model | An OpenAI-compatible gateway, set with `LLM_GATEWAY_URL` |
| Tests | pytest, ruff |

## Run it

You need Python 3.11 or newer.

```bash
cd projects/staff-ai-workflow-studio
pip install -e ".[dev]"
uvicorn studio.api:app --port 8080
pytest -q
```

Without `LLM_GATEWAY_URL` the page works and labels its fixed text.

## Technical details

- No database. The app keeps no record of what you type; the model gateway is a separate service.
- The playbook list stays in your browser's local storage.
- Hours are an estimate from made-up step times: a drafted step keeps 30% of its minutes, an assisted step 60% and a template step 40%. Treat them as a starting point for a short trial.
- `GET /health` reports whether a model gateway is set. The container listens on `$PORT`.
- Not included: sign-in, a real link to Salesforce or Slack, and storage shared between people.
