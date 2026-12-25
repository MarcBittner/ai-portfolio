# Support agent design studio

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://dialog-flow-design-studio.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Whoever designs a support assistant has to decide what customers ask for, how it answers by
phone, chat and text, and when a person takes over. This app shows those choices for a
home energy supplier and tests a revised design against the first draft.

**Live demo: [dialog-flow-design-studio.demo.tanglement.ai](https://dialog-flow-design-studio.demo.tanglement.ai)**

The supplier, accounts and amounts are invented.

![A power cut conversation and its handoff to the contact centre](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dialog-flow-design-studio/docs/main.webp)

## Try it

1. Under **1. Intents and journeys** read the six things customers can ask for, with sample wording and the steps of each. **Workshop handout (Markdown)** opens the same content as text.
2. Under **2. Talk to the agent** press **Try: outage with medical equipment**. The agent asks about medical equipment first, and the **Handoff to the contact centre** shows the priority as urgent.
3. Change **Channel** to **Voice**. The yes or no questions gain keypad choices such as "press 1". Change it to **SMS** to see reply hints and message segment counts.
4. Under **3. Test and refine** press **Run tests on both versions**. The first draft passes 3 of 10 scripted conversations and the revision passes 10, with a reason for each failure. **Show the compiled prompts** prints both prompts.
5. Under **4. Intent understanding on held-out phrasings** read how many of the unused sentences were understood.

## What it does

The app is one page with these parts.

| Part | What it does |
|---|---|
| Intents and journeys | Lists each request, its questions, its action and the team that takes it over |
| Talk to the agent | A conversation you can switch between two personas, three channels and two versions |
| Handoff to the contact centre | The queue, priority, reason, collected details and the conversation up to the handoff |
| Test and refine | Runs ten scripted conversations against both versions |
| Intent understanding on held-out phrasings | Scores sentences the classifier did not learn from |

## Why it is built this way

- **Written flows and a small local classifier produce the replies, so the same messages give the same answers.** There is no language model. The limit: it knows six requests, and unrelated text can still be taken for one of them. "my dog is blue" starts the power cut questions.
- **The rules in the revised prompt are also rules in the dialog engine.** The five rules cover unclear openings, confirmation, the safety question, upset customers and repeated questions. The limit: "this is so annoying" does not count as upset.
- **The revised version reads an account change back before making it.** The limit: agreement is found by looking for words such as yes or correct, so "that is not correct" goes through. The safety question takes the first yes or no in the reply, so "no idea" is taken as no.
- **The server keeps no conversation between turns.** The browser sends your messages each time and the server replays them, so a change of persona, channel or version applies from the first message. The limit: one request takes up to 30 messages, and each is cut at 300 characters.

![Test results for the first draft and the revision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/dialog-flow-design-studio/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> E[agent.py: dialog engine and channels]
  E --> C[nlu.py: intent classifier]
  E --> D[design.py: intents, personas, rules]
  A --> T[testing.py: scripted conversations]
  T --> E
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Pydantic, one HTML page |
| Intent classifier | TF-IDF over words and character trigrams, written in the project |
| Data | Python dictionaries in `design.py` |
| Tests | pytest |
| Container | Docker |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/dialog-flow-design-studio
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn dialogstudio.api:app --port 8080
```

Open port 8080 on your machine.

## Technical details

- **Classifier:** a sentence is compared with each example sentence.
- **Urgent priority:** set on a power cut handoff while a yes to the safety question is on record. A plain no at the read-back clears it.
- **Channels:** voice reads account numbers digit by digit and amounts in pounds. SMS splits text into segments of up to 160 characters.
- **Privacy:** what you type is sent to the server to work out the reply. The code does not store it.
- **Held-out set:** the 19 sentences are few and written by hand. Treat the score as a regression check, not an accuracy claim.
- **Not included:** audio, telephony, a real contact centre, sign-in and a language model.
