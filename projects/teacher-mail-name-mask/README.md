# Use AI on a teacher's mail without sending children's names

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://teacher-mail-name-mask.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Presidio](https://img.shields.io/badge/Presidio-2.2-555)](https://presidio.dataprivacystack.org/)
[![spaCy 3.8](https://img.shields.io/badge/spaCy-3.8-09A3D5?logo=spacy&logoColor=white)](https://spacy.io/)

A support desk wants help from AI with teachers' mails, but those mails name children. This app swaps
each name for a tag before an AI would see it, holds doubtful mails, and puts the names back into the reply.

**Live demo: [teacher-mail-name-mask.demo.tanglement.ai](https://teacher-mail-name-mask.demo.tanglement.ai)**

All mails, teachers, children and schools are made up.

![A teacher's mail, what the AI gets to see, and the reply with names put back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/teacher-mail-name-mask/docs/screenshot.png)

## Try it

**Take a 4-step tour** walks through these.

1. Press **Hide the names**. **What the AI gets to see** shows `<CHILD 1>`, `<BIRTH DATE 1>`, `<SCHOOL 1>` and `<ADULT 1>`. **The reply, names put back** shows a recorded answer.
2. In **The mail**, change "Maya" to another first name in both places. The AI's text stays the same and the reply uses the new name.
3. Under **Sample**, pick **A name that is also a word**. The state reads **Held for a person to check. Not sent to the AI.** and "Will" is marked.
4. Press **It is a name: hide it**. "Will" becomes a tag and the reply appears.

## What it does

| Part | What it does |
|---|---|
| The mail | Four samples, or your own text up to 1,000 characters |
| What the AI gets to see | The replaced text, updated as you type, doubtful words marked |
| Hold box | Says why a word is doubtful and asks you to decide |
| The reply | A recorded answer for the samples; otherwise why there is none |
| How well does it find names? | The count below, with every miss |

## How the AI is kept honest

- **The model only ever saw tags.** The four replies are recorded answers of a Claude model, made once from the saved prompts. A test fails if a sample name stands in any prompt.
- **A doubtful word stops the mail.** A word missing from an English word list, a word that is also a name, a stray capital, an initial, a long number or a full date holds it.
- **A reply is checked before it is shown.** An empty reply, an unknown tag or a broken tag is replaced by a plain rule-based answer, and the page says so.
- **An edited mail gets no stale reply.** A reply is shown only when the replaced text is exactly the one it was recorded for.
- **The misses are counted and listed.** On 60 made-up mails written after the rules were fixed: 116 names: 73 replaced automatically, 39 marked for a person, 4 missed. No mail cleared to send still had a name. All 4 misses sat in mails held for other words, so a person must read the whole mail.

![A mail held because one word may be a name](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/teacher-mail-name-mask/docs/detail.png)

A Claude model wrote the mails from [a prompt](scripts/mails_prompt.txt) that says nothing about the rules. One broken batch was run again. Titles and a bare "Ms." that the model had marked as names were unmarked by hand. It is a small test, not a promise.

## Who runs it this way

Presidio's own sample for [masking personal data in model calls](https://presidio.dataprivacystack.org/samples/docker/litellm/) masks values before the call and can put them back into the answer. Presidio is now a [community project](https://presidio.dataprivacystack.org/project_transition/). It warns that automated detection may not find everything.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> M[mask.py: find, number, hold]
  M --> P[Presidio with spaCy and own rules]
  M --> W[(English word list)]
  A --> R[reply.py: match, check, restore]
  R --> F[(Recorded replies)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript, no build step |
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Finding names | Presidio analyzer and anonymizer 2.2, spaCy 3.8 with `en_core_web_sm` |
| Data | Files in the package, no database |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 and network access to install.

```bash
cd projects/teacher-mail-name-mask
python3.11 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest -q
python -m mailmask
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** typed text goes to this server, is checked in memory and is not stored or sent to any AI model.
- **Limits:** English only, 1,000 characters. A name that is also an everyday word, in lower case, can slip through.
- **Data:** made-up mails; word list from [SCOWL](http://wordlist.sourceforge.net/), licence in `src/mailmask/data/words.LICENSE`.
- **Tests:** hold and recovery, reply check, name-free prompts, length limit, published count.
- **Assumption:** a name after a title or in the sign-off is an adult's; every other name is a child's.
- **Left out:** live model calls, mail links and accounts.
- **Main choice:** hold on doubt. Not taken: send and hope, which would have let 43 names leave in the test.
- **At ten times the size:** a larger model, the school's class list and a review queue.
- **Legal:** FERPA's [rules](https://www.ecfr.gov/current/title-34/subtitle-A/part-99) count names and birth dates as identifying. Tags alone do not make a mail anonymous. A vendor acting as school official must be under its direct control (34 CFR 99.31).
- **Where data is held:** typed text only in memory, while it is checked.
