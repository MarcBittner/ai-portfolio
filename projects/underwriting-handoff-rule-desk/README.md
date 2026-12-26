# When should the agent stop and ask the underwriter?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://underwriting-handoff-rule-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI agent reads insurance submissions and sorts them. If it asks the underwriter too little,
wrong decisions go out. If it asks too much, people click through without reading. This desk
lets a product or design lead set the rule for asking and see what it would have done on
audited files.

**Live demo: [underwriting-handoff-rule-desk-demo.tanglement.dev](https://underwriting-handoff-rule-desk-demo.tanglement.dev)**

All businesses, documents and numbers are invented.

![The rule, its score against two limits, and what happens to each file](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/underwriting-handoff-rule-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The rule in use lets 7 wrong decisions through and asks 25 questions. Of these, 19 could not have changed the decision. One more wrong decision was asked about and waved through in 4 seconds.
2. Turn on **Two sources disagree**. Four wrong decisions are caught, and questions rise to 29. Then choose **Only if the answer could change the decision**. Questions fall to 10.
3. Turn on **The newest source is too old** and **A person confirms each decline**. Both limits now hold: 0 wrong and 16 questions.
4. Open **Larkspur Metalworks**. This is the underwriter's screen. The application says furniture and the website says climbing gear. Each answer shows its quote and the decision it leads to. Pick one, and the audit result appears.
5. Go back and press **Renewals**. The same rule asks too much there. Open **Find the smallest change that keeps both limits** and press **Use this rule**. That exception applies to renewals only. **Pod brief** then holds the handoff for engineers.

## Screens

| Screen | What it does |
|---|---|
| Set the rule | Switches, two limits, the score, and what happens to each file |
| What the underwriter sees | One file, opened from the list: the question, quotes, corrections and undo |
| Read your own | Reads a submission you paste and applies your rule to it |
| Pod brief | The rule, the numbers, what is not proven, and an acceptance case per file, to copy or download |

## How the AI is kept honest

- **A question has to earn its place.** The agent tries the possible answers to each open fact against the guidelines. If they lead to the same decision, it does not ask. The limit: it only sees missing facts and the doubts you switch on. When sources agree and are wrong, it stays silent.
- **A model reading needs a quote.** On **Read your own**, code drops a model reading when its quote is not in the named document, or when the quote lacks the number. The limit: code does not check the business class, the yes or no on sprinklers, or whether a number belongs to that fact.
- **The model cannot settle a disagreement alone.** Word rules read the same text, and readings from both are kept. The limit: the word rules know common phrasings, so both can miss an odd one.
- **The screen says who read the text.** With no model, or a failed one, it reads "Read by word rules, not by a model" and gives the reason.
- **The brief says what a replay does not prove.** The replay assumes that a person who is asked answers right. The brief works out how many questions must really be read for the new rule to beat the old one, and turns that into a test.

![The underwriter's screen with two quoted sources and where each answer leads](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/underwriting-handoff-rule-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[34 audited files] --> E[engine.ts: open facts, next question, replay]
  G[guidelines.ts: quote, refer, decline] --> E
  E --> P[React page]
  P -->|pasted text| A[FastAPI]
  A --> R[reader.py: word rules and quote checks]
  R -. optional .-> M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page and rule engine | TypeScript, React 19, Vite, all in the browser |
| Server | Python 3.11, FastAPI, Uvicorn, httpx |
| AI | Optional chat gateway, set with `LLM_GATEWAY_URL` |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/underwriting-handoff-rule-desk
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm test
npm run build
cd ..
pytest
python -m uvicorn handoffdesk.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** rule settings and answers stay in the browser tab. Pasted text goes to the server, is read in memory and is not stored. With a gateway set, it is also sent there.
- **Gateway:** `LLM_GATEWAY_KEY` and `LLM_MODEL` are optional. After 12 calls in a minute the word rules take over.
- **Limits:** six facts and one simplified set of guidelines. Pasted text gets no confidence score.
- **Small sample:** the brief gives the 95% bound on the error rate and warns that the rule was chosen on the same files.
- **Tests:** the questions for each of the 24 submissions were worked out by hand under two rules, and the engine must match them.
- **Not included:** sign-in, a link to a real submission system, PDF reading and a log of real underwriter behavior.
