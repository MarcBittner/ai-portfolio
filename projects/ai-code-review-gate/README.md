# AI code review gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-code-review-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A coding agent can write changes faster than a person can read them. This app checks each
change against written rules, marks the line that breaks one, says who has to look, and drafts
the message that goes back to the agent.

**Live demo: [ai-code-review-gate-demo.tanglement.dev](https://ai-code-review-gate-demo.tanglement.dev)**

The changes and code shown are invented.

![A verdict with the breaking line marked in the diff](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-code-review-gate/docs/main.webp)

## Try it

1. Choose the change C-01. The agent says it added tests. The verdict is send back, the line that runs SQL built from a string is marked, and the claimed tests are missing.
2. Choose C-02. It is accepted, with no findings. Choose C-07: no findings either, but it touches sign-in code, so a person must review it.
3. In the paste box put a Python or TypeScript diff and press **Review pasted diff**.
4. Press **Run the check suite** to see whether each labelled snippet gave the expected finding.
5. Choose C-01 again and press **Write the note with the shared model**. With no model gateway set, the note written by the rules stays and the page says so.

## What it does

| Part | What it does |
|---|---|
| Pick a change | Eight sample changes, some with a claim from the agent |
| Read the verdict | The verdict, the reason, a note for the reviewer, the marked diff and the findings |
| Message back to the coding agent | A numbered list of fixes, ready to send |
| Or paste your own diff | Reviews a diff you paste |
| Conventions and checks | Lists the rules and runs the check suite |

The verdicts are send back, human review, accept with follow-up and accept.

## How the AI is kept honest

- **Code decides the verdict.** A high finding sends the change back. A medium finding or an owned path asks for a person. A model is asked only to word the note, when you press its button.
- **A model note is checked before it is shown.** It must be 12 to 120 words, contain the name of a file with a finding (or of a changed file), and use no digits the check cannot find in the findings. A few merge phrases such as approve or ship it are refused. Other wording, and whether the text is right, is not checked.
- **Owned paths are not accepted on their own.** A change whose `+++` line names a file starting with `auth/`, `migrations/`, `billing/` or `.github/` goes to a person, or back to the agent if it has a high finding. Deletions, moves out and binary changes are not caught.
- **The rules are line patterns, not a parser.** The line rules pick files by how the `+++` line ends: `.py`, `.ts`, `.tsx`, `.js` or `.jsx`. The size limit counts other files too. SQL put into a variable first and run later is not flagged, nor is a password in a file of another kind.

![The check suite with expected and found rules](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-code-review-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Diff parser]
  P --> R[Rules]
  R --> V[Verdict and agent message]
  V -->|on request| M[Model gateway]
  M --> C[Note check]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | Sample changes in the code, no database |
| AI | Optional chat completions gateway for the note |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later. Set `LLM_GATEWAY_URL` to use a model.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/uvicorn review_gate.api:app --port 8000
```

## Technical details

- **Rules:** 18 of them, for security, correctness, tests, docs and change size, each with a reason and a fix. Missing, removed and claimed tests and oversize changes have no line number.
- **Secrets:** the marked diff shows a found credential as written, and a finding's text can show it too.
- **Check suite:** 24 labelled snippets written next to the rules. It guards against regressions and does not measure accuracy on unseen code.
- **Privacy:** pasted diffs are not saved. A model request carries the change title, verdict, findings and the visitor's network address, not the diff.
- **Limits:** a pasted diff over 60000 characters is refused. `LLM_TIMEOUT` sets the wait on the gateway, 20 seconds by default.
- **Not included:** sign-in, a link to a code host, and a merge step. The verdict blocks nothing by itself.
