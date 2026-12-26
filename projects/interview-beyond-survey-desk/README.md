# What did the interview find that the survey missed?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://interview-beyond-survey-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Researchers ask the same people twice, with a questionnaire and with an AI interviewer. People say
things they did not tick, so the interview looks rich. But some of that is the interviewer's own
words, or the survey they had just read. This app takes both out and says which findings can go in the paper.

**Live demo: [interview-beyond-survey-desk-demo.tanglement.dev](https://interview-beyond-survey-desk-demo.tanglement.dev)**

All respondents and conversations are invented, and the effects in them were planted.

![Ten reasons for trusting healthcare less, with the share of interviews that add each one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/interview-beyond-survey-desk/docs/screenshot.png)

## Try it

1. Open the page. A plain count says 7 of the 9 reasons in the survey are something only the interview found. Below, an interviewer asks about health data and the respondent answers with a short yes.
2. Press **Take out what the interviewer named first**. 5 are left.
3. Press **Keep only interviews held before the survey**. 4 are left. Choose **Profit comes first**: 21.2% say it after the survey, 5.9% before it.
4. Press **Ask it of each panel**. 2 are left, and each reason says what to do with it.
5. Choose **Not being listened to**, then press **Not this reason** beside the mark with that name in the transcript. **Counted** falls from 336 to 335. **Undo my corrections** brings it back.

## What it does

| Part | What it does |
|---|---|
| Reasons for trusting less | Four steps, with the weighted share and its interval for each reason |
| What you can write | A sentence for the manuscript with the figures for each panel |
| Read the interviews behind it | The transcripts, with who named each reason first, and buttons to correct that |
| For whom does the interview add something? | Compares groups before and after giving them the same number of follow-ups |
| Your own study | Takes three CSV files and your codebook |
| Take it with you | Saves the results and the coded interviews |

## How the AI is kept honest

- **A model reads one transcript, and only when you ask.** The ledger itself uses the phrases in the codebook, which you can read and edit. The limit: phrases miss what people say in other words. **Answers with no reason found** lists longer answers where that happened.
- **The model must quote.** Code refuses a finding when its words are not in that turn, or the turn is the interviewer's. The limit: a real quote can still be put under the wrong reason, so you decide with **Count it**.
- **Code decides who said it first.** It looks for the interviewer's earlier turns, also in earlier conversations with the same person. The limit: it knows the interviewer's wording only through the same phrases.
- **A failed test is not read as a difference.** An order effect or a panel difference needs its own interval away from zero. Otherwise the reason is "Not settled". The limit: intervals are approximate.
- **Without a model the page says so.** You then get the answers the phrase list missed.

![After the four steps: what to do with each reason, and the order effect in detail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/interview-beyond-survey-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser tab, keeps files and corrections] -->|sent with each request| A[FastAPI]
  A --> I[intake.py: three tables]
  I --> C[coder.py: reasons and who named them first]
  C --> L[ledger.py: steps and verdicts]
  L --> S[stats.py: weighted shares and intervals]
  L --> B
  A --> R[reader.py: second reading, quotes checked]
  R -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Statistics | Python standard library, compared with statsmodels in the tests |
| Page | JavaScript and CSS without a build step |
| Second reading | A chat model at `LLM_GATEWAY_URL`, or fixed rules |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11.

```bash
cd projects/interview-beyond-survey-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m uvicorn beyondsurvey.main:app --port 8080
```

Then open http://localhost:8080. To work the ledger out again from the saved table, run `python -m beyondsurvey.reproduce` with the path of `coded-interviews.csv`.

## Technical details

- **Rule:** a reason holds when the lower end of its interval reaches the floor, 5% unless you change it. The figure that decides is the one from people interviewed before the survey, in each panel.
- **Intervals:** Wilson intervals on an effective sample size. The variance is taken between people, because one person gives several interviews. They are widened for the number of reasons tested.
- **Changed settings:** a sentence is marked exploratory once the floor, the topic or the correction differs from the plan.
- **Groups:** follow-ups were not given at random, so that table shows where a gap runs and not its cause.
- **Privacy:** the server stores no files. A second reading sends that one transcript and the codebook to the model.
- **Your files:** up to 8 MB together. Very large files are lost on reload, and the page tells you.
- **Not included:** sign-in, automatic coding by a model across a whole study, checks that the order really was random, and a measured error rate for the phrase list.
