# First six weeks in an inherited codebase

[![live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://inherited-codebase-first-weeks.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![license](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)

A new lead engineer inherits old code while customers still want features. This app lists what a repository is missing, orders the fixes over six weeks, and tests a proposed billing change before it ships.

**Live demo: [inherited-codebase-first-weeks.demo.tanglement.ai](https://inherited-codebase-first-weeks.demo.tanglement.ai)**

The three companies are invented.

![Gaps in a repository and the six-week plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/inherited-codebase-first-weeks/docs/main.webp)

## Try it

1. Press **Boarding-kennel bookings**. You see the gaps the scan found and what it saw for each.
2. Read the table under "Six weeks: fix one thing, ship one thing". The first week has two fixes: committed passwords and a deploy command.
3. Press the "Run patch B" button. It adds the late-fee waiver and changes the rounding. It shows "BLOCKED" and example bills that moved.
4. Press **Write my week-one note to the GM**. The note appears with its source.
5. Paste file names into the box under "Try it on your own repository" and press **Scan these paths**.

## What it does

| Part of the page | What it does |
|---|---|
| Company buttons | Three prepared repositories, in Rails, .NET and PHP |
| Gap table | Findings from fixed rules over file names and contents |
| Six-week table | Fixes in a set order, with a customer item or a placeholder beside each week |
| Patch buttons | Run one of three prepared patches and compare what it charges |
| Own-repository box | Scans pasted file names |
| Checks on the checker | Results of the labelled cases |

## How the AI is kept honest

- **Code decides the scan, plan and verdict.** A model only words the note. The limit: the scan goes by patterns in names and text, so it can miss or misjudge.
- **A patch is judged by what it charges.** Today's rule and the patch run over the same recorded inputs, and a patch ships only when the differences are the requested ones. The limit: an input outside the grid is not tried.
- **Patches are prepared, not generated.** The three per company are Python written in advance. The limit: this shows the check, not an agent at work.
- **The note has a filter.** A draft is replaced by a template when it has digits not found in the facts, one of five promise words, or shares no longer word with the customer item. The limit: a note about something else can pass, as can other promises, spelled-out numbers and wrong statements, so read the draft.

![A blocked patch with the bills that changed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/inherited-codebase-first-weeks/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Page] --> A[FastAPI]
  A --> S[Scan] --> W[Six-week plan]
  A --> B[Patch check]
  W --> N[Note writer]
  N -.->|optional| M[Model endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file |
| Data | Three repository snapshots written in `companies.py` |
| Model | Optional chat-completions endpoint |

## Run it

You need Python 3.11 or newer and a Unix shell.

```bash
cd projects/inherited-codebase-first-weeks
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

Then open http://127.0.0.1:8062. Set `LLM_GATEWAY_URL` to a service that accepts a chat-completions request with no model name or key. Without it, the note comes from the template.

## Technical details

- **Inputs:** the patch check uses 112 combinations for the kennel, 60 for the dental lab and 90 for the marina.
- **Pasted names:** more than 20,000 characters are refused, and lines after the first 2,000 are dropped. File contents are not known, so committed passwords and whether CI runs tests are not judged.
- **Privacy:** the pasted names are not stored by the app or sent to a model. For the note, the app sends the model facts from the prepared company and the visitor's forwarded address as an identifier.
- **Failures:** an unreachable model leads to the template. A wrong address or an oddly shaped reply, including an odd rate-limit reply, can fail the request.
- **Cases:** the eval command covers each company's scan and patches and one repaired repository. Rules and cases were written together, so this is not a measure of accuracy.
- **Not included:** a database, user accounts, or running code supplied by a visitor or a model.
