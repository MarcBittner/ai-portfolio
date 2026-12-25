# AI Workshop Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-workshop-planner-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company has bought AI tools, and its staff do not know what to use them for or what to keep out
of them. This app helps the person who trains them: it ranks everyday tasks, builds a session,
checks practice prompts for private data and suggests who needs more help afterwards.

**Live demo: [ai-workshop-planner-demo.tanglement.dev](https://ai-workshop-planner-demo.tanglement.dev)**

The client company, its tasks and its figures are invented.

![Everyday tasks ranked, with the payroll task on hold](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-workshop-planner/docs/main.webp)

## Try it

1. Look at the table under **1. Discovery**. "Draft follow-ups to open quotes" is first. The task with personal data is last and says **Hold for review**.
2. On the first row press **Plan session**. Section 2 shows a 90-minute team session with an agenda in five parts, a practice prompt and a job aid.
3. Set **Audience** to **Executive briefing** and press **Build session**. The session is now 45 minutes and ends with a decision on a pilot. **Download handout** saves it as a file.
4. Under **3. Practice**, press **Check prompt** on the sample text. It says "Stop", finds a card number, an email address and a money amount, and shows a **Safer version**.
5. Under **4. Follow-up**, change **Active users, week 4** for Sales from 7 to 2 and press Tab. Sales drops to 25%, and its follow-up goes from **On track** to **Dropping off**.

## What it does

| Part | What it does |
|---|---|
| Discovery | Ranks tasks by a rounded score of hours saved for the effort, personal-data tasks last, and takes new tasks you add |
| Build the session | Makes an agenda, practice prompt, job aid and rules for one of four audiences |
| Practice | Checks a prompt for private data and for five good habits |
| Follow-up | Suggests the next step for each team from its week 4 numbers |

## Why it is built this way

- **Fixed rules, no model.** The same input gives the same answer, so a trainer can rely on it in front of a room and explain it. The price is that the agendas follow four set patterns and do not adapt to unusual tasks.
- **Personal data goes to the back of the line.** A task marked as personal data ranks below the rest, whatever hours it would save. This depends on the trainer picking the right label: the same task marked as internal can come first.
- **The checker flags some private data and shows a safer copy.** It looks for card numbers of 13 to 16 digits, US Social Security numbers with hyphens, email addresses, US-style phone numbers with separators, amounts written as a $ sign and then a digit, and the words salary, wage, diagnosis, medical and disability. It misses names, passwords and other ways of writing these, and a long order number, or two phone numbers in a row, can look like a card.
- **The handout matches the session on screen.** Both come from the same built session, so there is no second text to keep up to date. If you change a choice, press the build button again first.

![The sample prompt stopped, with a safer version below it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-workshop-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  D[Sample client data] --> A
  A --> R[Rank tasks]
  A --> K[Build session and handout]
  A --> C[Check prompt]
  A --> F[Follow-up rules]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Static HTML, CSS and one script file, no build step |
| Server | Python 3.11, FastAPI |
| Data | Sample tasks and teams in `src/workshop/data.py`, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. No database and no key.

```bash
cd projects/ai-workshop-planner
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn workshop.api:app --port 8080   # http://localhost:8080
```

## Technical details

- **Privacy:** no sign-in, and the app does not store what you type. A prompt you check is sent to this app's server, not to an AI tool. Use made-up text on the live demo.
- **Hours saved:** people x times per week x minutes x 0.4, turned into hours. The 0.4 is an assumed share of time a draft saves, not a measurement.
- **Ranking:** hours saved divided by effort, which counts 1, 2 or 3, rounded to one decimal. Personal-data tasks go after the others.
- **Follow-up rules:** checked in order: under 60% still using it, then three or more wrong answers reported, then confidence below 3 out of 5.
- **Limits:** the server takes up to 50 tasks and 4,000 characters in a prompt. Tasks you add stay until you reload the page.
- **Data:** six tasks and four teams for one sample client.
- **Tests:** they cover the ranking, the agenda lengths, the prompt checker, the follow-up rules and most API routes. They also check that the practice prompt for each sample task passes the app's own checker.
- **Not included:** sign-in, saved workshops and a link to a real AI tool.
