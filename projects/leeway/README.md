# Leeway: how much may an AI decide alone?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://leeway-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-20232a?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
![Claude Opus 5.6](https://img.shields.io/badge/Claude-Opus_5.6-D97757)

Someone has to prove which cases an AI may decide alone. Leeway reads past expert decisions and gives a kind of case a verdict on how much may be
decided without a person, including that there is too little data.

**Live demo: [leeway-demo.tanglement.dev](https://leeway-demo.tanglement.dev)**

The main data is real public review decisions from California, with a second set from New York. The warranty data is invented.

![The map of case kinds with how many have earned running alone](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leeway/docs/main.webp)

## Try it

1. On the first screen, read the headline. No California kind has earned an AI the right to run alone, and one needs no AI. Change **Minutes a person spends per case** and the hours saved change.
2. Press **Open the nearest kind**. It opens weight-loss drugs, with the rule and **Every case it got wrong**.
3. Press **Test “approve every case”**. That shortcut is right 92.1% of the time, and the gate still blocks it because its floor is 0.896, under the 0.90 target.
4. Under **Ask the expert**, press **Use an example answer**, then **Propose a condition and replay it**. You see the results before and after, and the run waits for **Accept the condition** or **Reject**.
5. Open **Your file** and press **Try a generated warranty export**, then **Score it**. Each kind of warranty case gets its own verdict.

## Screens

| Screen | What it does |
|---|---|
| Map | Verdicts for the most frequent kinds of case, and what they are worth on your numbers |
| The rule | One kind: its rule and wrong cases, and for some kinds a form to test your own rule |
| Your file | Scores a CSV of your own decisions with rules built from its text and columns |
| Take away | Report and rule files, and a box to call the agent tool |
| How we checked | What was done to catch the data giving away the answer |

## Why it is built this way

- **The gate reads a floor, not an average.** It takes the lower end of a 95% interval on later cases. A short run of right answers does not pass: under 30 later cases with facts, the verdict is not enough data.
- **Rules are tested on cases held back.** For the California data the rule finder is handed the earlier cases and the later ones test the rule. A file without dates is split by a hash instead. A rule shaped after seeing test results needs fresh cases.
- **The agent tool never says deny.** It answers a well-formed question about a known case set with approve or route to a person. An unearned kind is routed. A kind marked no AI needed can be approved without answering questions, so the tool trusts the kind it is given.
- **The hindsight leak is measured.** Reviewers knew the outcome, so a word list cuts sentences that judge, and some get through. A word classifier can still guess the outcome from what is left better than from the request alone, so read agreement figures as upper limits.

![One kind of case with its rule, its errors and the gate's answer](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/leeway/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Public review file] --> C[Cut judging sentences]
  C --> E[Earlier cases] --> R[Rule finder]
  C --> L[Later cases] --> G[Gate]
  R --> G --> A[FastAPI app]
  A --> W[React page]
  A --> M[MCP tools]
  A -->|ask the expert| K[Claude, or a stored answer]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, React and TypeScript built with Vite |
| Rules | scikit-learn decision trees, a Wilson interval for the floor |
| Data | DuckDB reads the public files at build time |
| Model | Claude Opus 5.6, LangChain, LangGraph |
| Similar cases | llama-index-core and fastembed |
| Tests | pytest, Vitest, and a Playwright walk of the tour |

## Run it

Needs Python 3.11 or later, Node with npm, `curl` and a connection to download the public data and an embedding model.

```bash
pip install -e '.[dev]'
export LEEWAY_ROOT=$PWD
cd web
npm ci
npm run build
cd ..
leeway build -c adapters/dmhc.yaml
leeway serve
```

Then open port 8080. `ANTHROPIC_API_KEY` turns on live answers.

## Technical details

- **Data:** California independent medical review decisions, downloaded from the state's open data site and checked against a checksum; these are disputed denials, not a normal approval queue.
- **Labels:** some questions were written by one Claude model and answered by another. A spot check by the build agent agreed on 45 of 50, not by a clinician.
- **Limits on live calls:** 60 a day in all and 10 an hour per visitor.
- **Your file:** up to 5 MB and 20,000 rows. No model sees it.
- **More:** [evaluation](docs/EVALUATION.md) and [run it on yours](docs/RUN-ON-YOURS.md).
