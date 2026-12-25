# Claude Code enablement lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://claude-code-enablement-lab-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

Someone running an AI coding workshop for an engineering team needs to know where the team
really is, give it an exercise, and keep what was learned. This app does those three jobs with
fixed rules. No model is called.

**Live demo: [claude-code-enablement-lab-demo.tanglement.ai](https://claude-code-enablement-lab-demo.tanglement.ai)**

All teams, results and sample files are invented.

![A team's level on each of four tools and the workshop agenda](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claude-code-enablement-lab/docs/main.webp)

## Try it

1. On **1. Where is the team?**, press **Example: strong in code, nothing else**, then **Plan the workshop**. The team level is beginner, Claude Code shows power user, and the agenda starts with the Cowork lab.
2. Press **2. Run the lab**, then **Load a weak one** and **Grade it**. The score is 0. Press **Load a strong one** and **Grade it**: 100, ready to share.
3. Add a line at the end with `sk-abcdefghijklmnopqrstuvwx` and press **Grade it** again. The score drops to 60 and a warning names a secret.
4. Press **3. Codify the pattern**. The form already holds a failed result for a retail bank. Press **Add result**. On a fresh start this is the third result for that pattern, and its decision becomes "fix before reuse".
5. Press **Show methodology** to see the generated page.

## Screens

| Screen | What it does |
|---|---|
| Where is the team? | Tick habits on four tools, get a level for each and a lab agenda, weakest first |
| Run the lab | Grade a CLAUDE.md, the project rules file that a coding assistant reads |
| Codify the pattern | Record how a way of working went, and see whether it has earned a place in the method |

The four tools are Claude Code, Claude for Work, Cowork and the developer platform.

## Why it is built this way

- **A step counts only when every step before it is done.** A later habit is listed as skipped ahead and not counted. The limit: the ticks are the team's own word, and nothing checks them.
- **The rules file is graded by seven visible checks.** Each has a weight, and the page shows which passed. The limit: the checks look for words, not meaning. Repeating a short list of the right words scores 100.
- **A matched secret costs up to 40 points and blocks the ready grade.** The limit: it matches few shapes. A key with a hyphen right after `sk-` and a few characters, such as the sk-proj- kind, can pass, and so does "password is hunter2".
- **A pattern joins the methodology after 3 results and 70% success.** Below that it waits for more results or is marked to fix. The limit: results are whatever a visitor types, and nothing checks for duplicates.

![A rules file losing points because a secret is written into it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claude-code-enablement-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> L[ladder.py]
  A --> G[lab.py]
  A --> P[patterns.py]
  P --> M[(Results in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web | FastAPI, Pydantic and Uvicorn, with one static HTML page |
| Rules | Plain Python and regular expressions |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. Run these from the repository root.

```bash
cd projects/claude-code-enablement-lab
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn enablab.api:app --port 8080   # then open http://localhost:8080
```

## Technical details

- **Levels:** no step or one step is beginner, two is regular, three is advanced, four is power user. The team level comes from the average across the four tools, rounded, with an exact half going to the even number.
- **Weights:** commands 20, boundaries 20, conventions 15, testing rule 15, layout 10, review 10, secrets 10.
- **Grades:** 80 or more with no warning is ready to share. Otherwise 50 or more needs work, and less is not usable yet. A file under 40 words gets a warning, and one over 1,500 words loses up to 10 points.
- **Size:** the grader refuses a file over 20,000 characters.
- **Promotion:** a pattern needs at least 3 results, and at least 70% of them marked success. A partial result does not count as success.
- **Privacy:** there is no sign-in. Visitors share one results library, and others can read the sectors and notes you add.
- **Data:** the starting results are written in `patterns.py`. A restart restores them.
- **Not included:** no database, no saved workshops and no model.
