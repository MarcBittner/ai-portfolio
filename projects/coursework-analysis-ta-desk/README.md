# Coursework desk for teaching assistants

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://coursework-analysis-ta-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A teaching assistant has to grade fairly, reply quickly and notice when an AI tool made
something up. This desk reads a student's work next to the source document, flags figures and
contact details to look at, suggests points, and checks the feedback before it goes out.

**Live demo: [coursework-analysis-ta-desk.demo.tanglement.ai](https://coursework-analysis-ta-desk.demo.tanglement.ai)**

The students, documents and assignments are invented.

![A student's work with the source document, two flags and the rubric](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coursework-analysis-ta-desk/docs/main.webp)

## Try it

1. The page opens on Student F. Under **2. Flags to look at first** you see figures that are not in the source document and contact details copied into the report.
2. In **3. Rubric, with evidence**, each criterion shows suggested points, and a matching sentence where it finds one.
3. In **5. Feedback to the student**, add the line: Obviously "the robot does it all". Press **Check my feedback**. It reports a quote that is not in the work and a word to reword.
4. Press **Mark ready to release**. It answers "Not ready" with the same problems. The demo sends nothing.
5. In **7. Office hours: analyze any text**, press **Analyze**. You see reading ease, hedged sentences, absolute claims, passive voice, personal data and a copy with the recognised contact details masked.

## What it does

It is one page with numbered sections.

| Section | What it does |
|---|---|
| Pick a submission | Choose a student and read the task, the source and the work |
| Flags to look at first | Figures not in the source, copied contact details, absolute claims |
| Rubric, with evidence | A level and points per criterion, with matching sentences |
| Linguistic and document analysis | Counts, reading ease, tone words, hedges, absolute claims, passive voice, figures, personal data |
| Feedback to the student | A draft from a template, a check, and an optional rewording by a model |
| Your class this week | Scores, three discussion exercises on missed skills, draft messages to some students |
| Office hours: analyze any text | An analysis of pasted text, up to 6,000 characters |

A draft message is written for each student with nothing handed in, and for each with a
suggested score under 50.

## Why it is built this way

- **The measures are plain code.** Word lists and patterns produce them, so you can trace a number back to the text. The limit: they are rough, and personal data means email addresses, some ten-digit phone numbers and ids written as ACCT- and digits. Other forms of these pass, and so do names and street addresses.
- **The rubric suggests, and the assistant decides.** It shows the sentence that matched. The limit: it matches words, not meaning, so a sentence saying nobody will check the output can still earn the point for checking.
- **Feedback is checked before release.** The check looks for a wrong quote, a missing one when a criterion is met, contact details, new figures, harsh words, and a draft with none of the words next, try, add, question or check. The limit: it expects 8 or more characters in straight double quotes and can misread shorter ones. It misses names and numbers written as words, and lets 1, 2 and 500 through.
- **A model may reword, and its text must pass that check.** After a rewording, a line under the buttons names its source. The limit: the check does not compare meaning, so read the rewording before you use it.

![The feedback box with the problems found by the check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/coursework-analysis-ta-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> N[Text analysis]
  A --> G[Rubric, template and feedback check]
  G --> D[Invented course data in code]
  A -->|reword only| M[Model gateway]
  M --> G
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its script inline |
| Model | An optional gateway with a chat completions API, called with `urllib` |
| Data | A Python module with three assignments and six submissions |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Python 3.11 or newer. No model is required. From a clone of the repository:

```bash
cd projects/coursework-analysis-ta-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn tadesk.api:app --port 8080
```

Then open port 8080 on your own machine.

## Technical details

- **Model:** set `LLM_GATEWAY_URL` to use **Reword with a live model**. With no gateway set, or when the gateway answers with HTTP 500 or refuses the connection, the template draft is put back, replacing your edits. Some broken replies end in a server error instead.
- **What is sent:** the reword request carries a fixed instruction, the template draft with contact details masked in its quotes, and a visitor address in a header.
- **Data:** the server stores nothing you type.
- **Tests:** they cover scoring, the flags, masking, the feedback check, the class plan, an unknown id and the missing gateway.
- **Not included:** sign-in, uploading your own assignments and sending messages.
