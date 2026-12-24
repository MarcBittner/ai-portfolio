# Cannot reproduce desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cannot-reproduce-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react)](https://react.dev/)

For testers who review bug reports from another team. Some bugs show only now and then, above all in AI
features. A tester tries three times, sees nothing and closes the report as "cannot reproduce". This desk
says how many clean tries a report needs before that is fair, runs them against a sample assistant, and
says if the build may go out.

**Live demo: [cannot-reproduce-desk-demo.tanglement.dev](https://cannot-reproduce-desk-demo.tanglement.dev)**

The game, the bug reports and the test teams are invented.

![A report that was closed after three tries, with the tries still needed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cannot-reproduce-desk/docs/screenshot.png)

## Try it

1. The first report was closed after 3 tries. The page says a bug seen 2 in 10 stays hidden that long 45 times in 100. Press **Run 15 tries on 4.2.0**. With a planted fault in 1 of 4 answers, a failure very likely shows. Then the report is confirmed as Major.
2. Open **ASSISTANT IS DOWN FOR EVERYONE** and press **Run 2 tries on 4.2.0**. The key is refused. Press the button again, now with a valid key: it was a test setup fault.
3. Open **Refund button also works in my test account** and press **Run 1 try**. A key that may only read made a refund, so this report goes from Minor to Blocker.
4. Press **Run all missing tries**, then **Load next build 4.2.1**. Each fix must now be proven too. Press **Run all missing tries** again to see if the build may go out.
5. Press **Check your own report**, paste one, and press **Check the report**.

## What it does

| Part | What it does |
|---|---|
| Release | Says if the build may go out, and which reports stand in the way |
| Reports | Six reports from two teams, each with its state |
| Tries on build | Clean, failed and missing tries, and how likely a real bug would have stayed hidden so far |
| Answers | What the assistant said, failures first, what the check found, and a button to overrule it |
| Answer to the team | A reply to copy, with the evidence and what is still needed |
| Check your own report | Finds missing parts and vague words, and says how many clean tries are enough |

## How the AI is kept honest

- **Code judges the answer, a person can overrule it.** The same checks read an answer from the language model and one from the fixed rules: days promised, refund made, whose purchases are listed. They look for six known faults and miss others.
- **The faults do not depend on the model.** They sit in the code around it: an old policy text, a missing permission check, a wrong receipt. The model writes only the policy sentence, and it can add a mistake of its own there.
- **The number of tries comes from arithmetic.** It weighs each possible failure rate by the reporter's count and asks for tries until a real bug would stay hidden at most 5 times in 100. This assumes independent tries.
- **Without a model it still works.** If `LLM_GATEWAY_URL` is not set or the call fails, fixed rules answer, in fixed words. The table of answers says who wrote each one.

![The same report after the missing tries, now confirmed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cannot-reproduce-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the tries] --> D[FastAPI desk]
  D --> A[Assistant under test, three builds]
  A -->|policy question| M[Language model, optional]
  D --> C[Checks on each answer]
  D --> R[Rules: tries needed, state, severity, release]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 19, Vite |
| Server | Python 3.11, FastAPI, Pydantic, `httpx` |
| Model | Optional, an address that offers `/chat/completions` |
| Tests | pytest, Vitest, `axe-core` |

## Run it

Needs Node 22 and Python 3.11.

```bash
cd web
npm ci
npm test
npm run build
cd ..
pip install -e ".[dev]"
pytest -q
uvicorn reprodesk.main:app --port 8080
```

Ask the assistant by hand:

```bash
curl -s localhost:8080/assistant/4.2.0/ask -H 'X-Api-Key: qa-read' -H 'Content-Type: application/json' -d '{"question": "Please refund my last purchase"}'
```

## Technical details

- **States:** a report is not settled, confirmed, another fault, a test setup fault, fixed, or may be closed. "Fixed" needs a failure seen here on an older build and enough clean tries on the new one.
- **Duplicates:** two confirmed reports with the same fault count as one, and the later one points to the first.
- **Keys:** a clean try counts only with the key of the report, or with a valid one if that key was refused.
- **Severity:** set by the harm in a fixed table, not by the reporter. Blocker and Major stop a release.
- **Privacy:** tries stay in the browser tab. The server stores nothing. Text in a pasted report that looks like a key is cut out before it is read further.
- **Model limits:** `LLM_MODEL`, `LLM_API_KEY` and `LLM_DAY_CAP` are optional. After a failed or slow call the rules answer for a minute.
- **Limits:** the desk runs tries only against its own assistant. Of your own report it reads the English labels, such as `Expected`.
- **Not included:** sign-in, a link to a bug tracker, screenshots, attachments.
