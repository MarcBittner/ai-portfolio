# From customer calls to a build decision

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://practitioner-problem-to-launch-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

You talk to health practitioners and each one tells you what eats their week. This app
turns those call notes into a ranked list of problems, a decision to build, probe or skip,
and a small first release to ship.

**Live demo: [practitioner-problem-to-launch-desk-demo.tanglement.dev](https://practitioner-problem-to-launch-desk-demo.tanglement.dev)**

The sample calls are invented.

![A build verdict for the top problem, with the numbers behind it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/practitioner-problem-to-launch-desk/docs/main.webp)

## Try it

1. Read the three sample calls and press **Find the problems**. Each problem shows how many calls raised it, hours a week, quotes and a next question.
2. Press **Evaluate this one** on the lab results problem. The verdict reads build, with the figures and a launch brief below.
3. Change **Price per month ($)** to 500. The verdict turns to skip, and the reason shown is the price.
4. Set the price back to 29, fill in **What happened after launch** and press **Add to the log**. For one entry, you have a few seconds to press **Undo** before it is saved.

The model is a shared one, so step 1 can be slow.

## What it does

The app is one page with these parts.

- **What practitioners said:** the sample calls, or your own notes, one call per paragraph.
- **What is actually broken:** problems ranked by how many calls raised them, then by hours.
- **Is it worth solving:** adopters, price, hourly value and build day cost, with verdict, payback and margin.
- **Ship a slice, then learn:** unless the verdict is skip, the first release, design details, what to learn, when to stop, and a log.

## How the AI is kept honest

- **The model only words the problem.** It gets the quotes for up to two problems and is asked for one sentence each. The ranking and the verdict do not read it.
- **Its sentence is shown beside real quotes.** Nothing checks the sentence against them, so read the quotes before you repeat it.
- **Problems are found by word matching.** Six known problem types have their own word lists. It matches letters, even inside other words, so read the quotes.
- **Hours are a rough reading.** It reads simple forms such as "4 hours" from matching sentences and averages them, and assumes 2 when it reads none. Other ways of writing time can be missed or misread.

![Ranked problems with the practitioners' own words](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/practitioner-problem-to-launch-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> A[Django REST API]
  A --> K[Word matching] --> S[Scoring rules] --> P
  A --> M[Model gateway] --> P
  A --> D[(SQLite log)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, Django, Django REST framework, gunicorn |
| Data | SQLite |
| Page | One HTML template with its own script |
| Model | A gateway with a chat completions API |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. `LLM_GATEWAY_URL` is optional.

```bash
cd projects/practitioner-problem-to-launch-desk
pip install -e ".[dev]"
pytest -q
python manage.py migrate --run-syncdb
python manage.py runserver 8080
```

Then open http://127.0.0.1:8080.

## Technical details

- **Verdict rules:** build needs the problem in about two thirds of calls or more, a price no more than a quarter of the value, and payback within three months. Probe needs more than a third of calls, payback within six months and a price up to 0.4 of the value.
- **Value:** hours a week times 4.3, times the hourly value, halved.
- **Your own notes:** the server reads the first 8 calls, each up to 4000 characters. The page's count of calls can then be wrong.
- **Privacy:** there is no sign-in. The log is filed under a random key kept in your browser. With a model configured, quotes from your notes are sent to it.
- **Without a model:** with no gateway set, problems and verdicts work, with no worded sentence.
- **Tests:** pytest covers extraction, scoring and the API.
- **Not included:** recording or transcribing calls, and accounts.
