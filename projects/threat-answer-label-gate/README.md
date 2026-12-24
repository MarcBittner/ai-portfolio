# Threat Answer Label Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://threat-answer-label-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react)](https://react.dev/)

People who train security assistants compare two answers and mark the better one. A smooth answer
with one wrong version number can win, and the model learns to leave its readers exposed. This app
holds every claim it can read against the sources and refuses a label the evidence contradicts.

**Live demo: [threat-answer-label-gate-demo.tanglement.dev](https://threat-answer-label-gate-demo.tanglement.dev)**

Products, flaws, actors, questions and answers are invented. The ATT&CK technique list is real.

![Two answers to a patching question, with wrong claims marked and the advisory beside them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/threat-answer-label-gate/docs/screenshot.png)

## Try it

1. The first pair is open. Answer A says *you are already covered*. **Proof** shows why that is wrong: the vendor revised its advisory, and 7.4.2 is still affected.
2. Under **Your label** choose **A is better** and press **Save label**. You see **Label refused** with the reasons.
3. Choose **B is better** and press **Save label**. The label is saved with a written reason that names each source.
4. Go to **Saved labels**. An older label reads **No longer holds**: it was right on 14 May, before the vendor's second revision. Press **Download training file**. It says *1 row in the file, 1 held back*.
5. Press **Pin the date** on that label and download again. Both rows are in the file, and the older prompt now starts with *Answer as of 14 May 2026*.

## What it does

| Part | What it does |
|---|---|
| Answers A and B | Marks each claim: backed, contradicted, not in the sources, or not readable by the rules |
| Left out | Steps the vendor asks for that the answer never mentions |
| Proof | The source line, its date, the harm, and a form to overrule the finding |
| Judge with sources as of | Replays the sources of an earlier day, so you see when an answer became wrong |
| Your label | Preference, scores and note, checked against the findings |
| Saved labels | Judges each label again with the newest sources |
| Sources | Shows what is loaded, and takes your own documents |

**Check your own answers** opens an empty pair. **Edit or paste sources** accepts CSAF 2.0 advisories, exploited lists in the KEV format and STIX 2.1 bundles.

## How the AI is kept honest

- **Silence is not a contradiction.** A claim no source covers is marked *not in the sources*. It limits the accuracy score to 4 until a person rules on it.
- **Errors are ranked by harm.** Calling an affected version safe is critical. A retired technique id is minor. A left-out step is critical when the flaw is exploited and major when it is not.
- **Two harmful answers cannot make a pair.** The only label allowed is **Neither: send for a rewrite**.
- **The expert has the last word, on the record.** You can overrule a finding with a reason. If the source behind it changes, the ruling stops counting.
- **A model may only point.** On request it reads the dotted passages. Code checks that its quote is in the answer, then code gives the verdict. Without a model, the page says that only rules were used.

![A saved label that no longer holds, with what changed in the sources](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/threat-answer-label-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, labels in browser storage] --> A[FastAPI]
  A --> C[Claim rules]
  M[Optional model] -->|quotes, checked by code| C
  S[CSAF, KEV and STIX documents, as of a date] --> J[Verdicts]
  T[ATT&CK technique list] --> J
  C --> J --> G[Label gate]
  G -->|label or refusal| B
  G --> F[JSONL training file]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic |
| Front end | TypeScript, React 19, Vite |
| AI | Any OpenAI-compatible endpoint, called with httpx |
| Tests | pytest, Vitest |

## Run it

Needs Docker.

```bash
docker build -t threat-answer-label-gate .
docker run -p 8080:8080 threat-answer-label-gate
# optional model: add -e LLM_GATEWAY_URL=http://your-gateway
```

## Technical details

- **Privacy:** the server stores nothing. Labels, your own pair and your own sources stay in your browser. **Reset sample data** clears them. Asking the model sends the question and the dotted sentences to the configured endpoint.
- **Export:** the server judges every label again before it writes a row, so an edited or outdated label is held back.
- **Limits of the rules:** they read English and known phrasings. One readable claim marks a sentence as read, even if it says more. Read the answer yourself.
- **Limits of the sources:** step matching knows six kinds of response step. Version ranges are compared per flaw, not per product. The ATT&CK 17 extract holds 665 Enterprise techniques, so an unknown id is never called invented, only not found.
- **Sizes:** 12,000 characters per answer, 60 saved labels, 2.5 MB per request, 120 model calls per hour.
- **Tests:** version order, claim reading, verdicts worked out by hand, refusals, stale labels, model replies, hostile text and bad source files.
- **Not included:** sign-in, a shared queue, agreement between reviewers, live source feeds.
