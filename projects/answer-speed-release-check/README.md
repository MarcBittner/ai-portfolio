# Faster answers about company filings: are they worse?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://answer-speed-release-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Claude Sonnet and Haiku](https://img.shields.io/badge/recorded-Claude_Sonnet_and_Haiku-D97757)

A team's AI answers investors' questions about companies' yearly reports ("filings"). For a change meant to speed
it up, this page shows how much faster, which answers got worse, and whether to put it live.

**Live demo: [answer-speed-release-check.demo.tanglement.ai](https://answer-speed-release-check.demo.tanglement.ai)**

The three companies, their filings and the 40 questions are made up.

![A change measured: the decision, times before and after, and the question that got worse](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/answer-speed-release-check/docs/screenshot.png)

## Try it

1. Keep question 28 and **Run steps 1 and 2 at the same time**, then press **Measure the change**. You see **Release it**. The typical first word comes after 3.4 s, not 3.8 s; the slow one after 4.8 s, not 6.6 s. No right answer is lost.
2. Press **Replay at real speed** to watch both runs.
3. Choose **Skip step 4, the check** and question 39, then measure. It is faster still, but question 39 got worse: the answer can no longer tell which figure is 2025's. The release rule still passes, and says to read that question first.
4. Choose **Smaller, cheaper AI model for step 3** and measure. The typical first word is not sooner, so the page says **Do not release**.
5. Choose **Run steps 1 and 2 at the same time** and **They fail once** for the report's notes. Today 2 answers have a part missing. Side by side, none do.
6. Choose **They stay unavailable**. Answers say which part is missing, and the page gives no release decision.

**Show me in 4 steps** walks through it. **Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Four steps | Numbers finds figures, Notes reads the notes, Write drafts, Check corrects the draft |
| Three changes | Numbers and Notes at the same time, a smaller model for Write, or no Check |
| Source failure | Notes fails once or stays down; it is tried again only within 4 seconds of the question |
| Decision | Release only if faster, no new untraced figure, and a loss of more than 4 answers is ruled out; no decision from a run with the source down |
| One question | Both runs on one time scale, each step's words, and the filing |

## How the AI is kept honest

- **Answers are recorded, not live.** 520 calls to Claude Sonnet and Haiku were made once at low effort (no hidden reasoning before the answer), each with its measured time and size. The page replays them. See `prompts/` and `tools/record.py`.
- **Code reads every figure.** `scoring.py` looks each one up in the filing, or one sum away from it. A right answer needs the expected figure and words, and no figure it cannot trace.
- **A small test set is treated as small.** The change in right answers has a 95% range (Agresti and Min). "No difference can be seen" is a possible result, and it is not a pass by itself.
- **A missing part is named by code.** The page states which source did not answer, whatever the model wrote.
- **The release note is checked.** With `LLM_GATEWAY_URL` set, a model may word it. It must start with the same decision and use no new number, else a fixed rule words it. The page says which you read.

![One question before and after: with the check skipped, the answer is no longer firm](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/answer-speed-release-check/docs/detail.png)

## Who runs it this way

- A fixed question set run on every change: [Demystifying evals for AI agents](https://www.anthropic.com/research/demystifying-evals-for-ai-agents).
- Independent calls together, dependent ones in order: [Parallel tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/parallel-tool-use).
- The range used here: [PropCIs, diffpropci.mp](https://search.r-project.org/CRAN/refmans/PropCIs/html/diffpropci.mp.html).

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> P[pipeline.py: asyncio steps, retry, time limit]
  R[(recordings.json)] --> P
  A --> S[scoring.py and verdict.py]
  A --> N[note.py]
  N -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript without a build step |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Steps | `asyncio` tasks on a clock that jumps, so 40 recorded questions run in milliseconds |
| AI | Recorded Claude answers; optional OpenAI-compatible gateway through httpx |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/answer-speed-release-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m speedcheck
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** nothing is typed or stored. Each request is computed on its own, so visitors do not see each other.
- **Limits:** each call was recorded once, so a second recording could change a verdict. Calls were made four at a time through the `claude` command line, so times and token counts include what it adds.
- **Limits of the scoring:** a correct figure two sums away is marked red, unless the filing's data names it. "Cannot be confirmed" counts as no answer. A wrong direction ("rose" for "fell") with right figures passes. The source failure is made up on purpose.
- **Assumption:** the 4 second limit and the allowed loss of 4 answers are settings chosen for this demo.
- **Left out:** live steps, a question box, advice.
- **Main choice:** replayed recordings, so every visit matches. Not taken: live calls, with a new verdict each time.
- **At ten times the size:** run the question set in a job queue, record each question several times, and keep results per release.
- **Data and law:** no personal data, no real figures.
