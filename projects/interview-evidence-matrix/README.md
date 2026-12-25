# Interview evidence matrix

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://interview-evidence-matrix.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

After a job interview, this page turns the transcript into a table of the skills the job needs.
Each skill is marked as shown, only mentioned, missing or not discussed. A rated skill points to
a line the candidate said, so the hiring team can read it.

**Live demo: [interview-evidence-matrix.demo.tanglement.ai](https://interview-evidence-matrix.demo.tanglement.ai)**

All interviews and candidates are invented.

![A skills matrix in which each rating quotes a line of the interview](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/interview-evidence-matrix/docs/main.webp)

## Try it

1. The matrix is built when the page opens. Click the first row to see its line in the transcript. Reading about vector search is rated "claimed", and SQL "not discussed".
2. Under "Unsupported claims", press "Invents a quote", then "Counts reading about it as doing it". Each is rejected with the reason.
3. Pick "Names every tool, shows no work" and press **Build the matrix**. No skill is rated "demonstrated".
4. Pick "The interviewer did the talking" and press **Build the matrix**. The coaching panel names the leading questions.
5. Pick the first interview and press **Ask the model first**. The result heading says whether the model or the rules built the matrix.

## What it does

| Part of the page | What it shows |
|---|---|
| Interviews | Six invented interviews, one of them with nothing to rate |
| Interview transcript | The numbered lines. Clicking a rated row highlights its line |
| Unsupported claims | Six wrong matrices that the checks reject |
| Interviewer coaching | Share of words spoken, and some off-limits or leading questions |
| Audit | Approve or reject decisions, which change nothing outside the app |
| Eval | The offline results for the interviews and wrong matrices |

## How the AI is kept honest

- **Code sets the bar for each rating.** Phrase patterns derive a rating from the transcript, and a model matrix with a different rating is rejected. The patterns are written for these interviews and are untested on real ones.
- **A rated skill quotes the candidate.** The quoted text is matched against a candidate line that mentions the skill, ignoring case and reading most punctuation as a space. Fragments of words can pass. Rows marked "not discussed" are not checked for a quote.
- **The summary gets a light check.** Each run of digits in it must appear somewhere in the transcript, line numbers included. Its words are not checked.
- **A rejected answer is not used.** Code runs the same checks on a model matrix as on the rules' matrix. Some malformed model replies end in a server error.
- **Silence is not a low score.** In a matrix, a skill with no matching candidate line is "not discussed" and becomes a question. A skill described in other words can be missed.

![A rejected claim with the failed check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/interview-evidence-matrix/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[Rules that rate the transcript]
  A -.->|optional| M[Chat completions endpoint]
  R --> V[Checks on the matrix]
  M --> V
  V --> Q[Questions for the next round]
  A --> L[Decision list in memory]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI, Uvicorn and Pydantic |
| Page | One static HTML file with inline script |
| Data | Invented transcripts in code, no database |
| AI | Optional chat completions endpoint |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/interview-evidence-matrix
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
PYTHONPATH=src pytest -q
PYTHONPATH=src python -m gate.evaluate
PYTHONPATH=src uvicorn gate.api:app --port 8080
```

Then open http://localhost:8080 in a browser. To use a model, set `LLM_GATEWAY_URL` to the base address, without /v1, of an OpenAI-style chat completions service that needs no key and no model name.

## Technical details

- **Roles:** an engineering role with five skills and a customer success role with three.
- **Model:** the checks expect a row for each skill and a short summary, as JSON.
- **Privacy:** a configured endpoint receives the whole transcript and a visitor id taken from the request.
- **State:** decisions are shared by all visitors and reset on restart.
- **Eval:** the cases are written for this project, so a pass shows the checks work on them, not accuracy on real interviews.
- **Limits:** built-in text transcripts only, no audio, no sign-in and no real candidate file.
