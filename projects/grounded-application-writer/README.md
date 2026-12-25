# Grounded application writer

[![Live demo: not running](https://img.shields.io/badge/live_demo-not_running-lightgrey)](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/grounded-application-writer#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A job seeker who lets software draft an application risks sending claims that are not true.
This app matches up to 10 requirements of a posting to lines in one background file, drafts
sentences that cite those lines, and checks a draft against what it cites.

**Live demo: [not running, run it from the code](https://github.com/MarcBittner/ai-portfolio/tree/main/projects/grounded-application-writer#run-it)**

The candidate, their background and the job postings are invented.

![Requirements matched to background facts, with one gap](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/grounded-application-writer/docs/main.webp)

## Try it

Start the app as shown under Run it, then open http://127.0.0.1:8080.

1. The first posting is loaded. Press **Draft cover note**. You see each bulleted requirement with a fact id and a score, and the Rust requirement shows as a gap.
2. Under **Writer**, pick **Model via shared gateway** and draft again. With no gateway set, the page says it fell back to the offline writer.
3. Under **Application question**, press one of the two questions. You get an answer made of cited facts.
4. Open **2 Check a draft** and press **Check claims**. The sample is bad on purpose, and each of its four sentences is rejected with a reason.
5. Open **3 Checker eval**. The full checker passes, and five weakened versions show as blocked.

## Screens

| Screen | What it does |
|---|---|
| Draft | Maps a chosen posting to facts, writes the draft, answers a question and lists the source file |
| Check a draft | A pasted draft of up to 2000 characters |
| Checker eval | Scores six versions of the checker on labelled sentences |

## How the AI is kept honest

- **Plain digits in a sentence must appear in a cited fact.** The offline writer copies facts, and the checker compares digits after removing commas. The limit: spelled numbers are not compared, so they can pass.
- **A requirement with too weak a match is shown as a gap.** Matching is word overlap weighted by rarity, with a fixed threshold. The limit: a synonym can be missed, and shared words can match the wrong fact.
- **Five weakened versions of the checker are blocked by the gate.** The gate compares recall and false alarms with a stored baseline. The limit: the labelled sentences were written together with the checker.

![A bad draft with the rule each sentence broke](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/grounded-application-writer/docs/after.webp)

To use a model, set `LLM_GATEWAY_URL` to a gateway. A model is sent at most two matched facts.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> M[Requirement matcher]
  M --> F[Background facts]
  A --> W[Writer]
  W -.optional.-> G[Model gateway]
  W --> C[Claim checker]
  A --> C
  A --> E[Eval with baseline]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Pydantic, uvicorn |
| Page | One static HTML file with its own script |
| Model | Optional chat completions gateway, called with urllib |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Python 3.11 or newer. Run these from the repository root.

```bash
cd projects/grounded-application-writer
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m appwriter.evaluate
uvicorn appwriter.api:app --port 8080
```

## Technical details

- **Data:** 14 invented facts, three postings and two questions. Some facts also list claims they do not support, such as "published".
- **Checks:** a source citation, figures, banned phrases, unsupported claims, word support and copying from the posting.
- **Limits:** edits in the posting box are not used for the draft.
- **Credits:** each visitor id starts with 30. A readable model reply costs credits by text length, down to a balance of zero, even when the offline draft is shown instead. Picking the offline writer costs nothing. Credits are kept in memory.
- **Privacy:** a model draft sends up to two matched facts and a visitor id from the request to the gateway, not the posting.
- **Failures:** if the gateway refuses the connection or keeps returning an error status, the offline writer is used and the page says so.
- **Not included:** a real candidate file, job search or sending applications.
