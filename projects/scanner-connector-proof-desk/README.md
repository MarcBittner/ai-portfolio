# Scanner Connector Proof Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://scanner-connector-proof-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A customer has a security scanner of their own, and an engineer writes the connector that turns its findings into tickets.
The first import looks fine. A day later the same flaws come back as new tickets, and open flaws are closed as fixed. This desk
replays two scans in a row, shows that damage beforehand, and gives you the connector file once it passes.

**Live demo: [scanner-connector-proof-desk-demo.tanglement.dev](https://scanner-connector-proof-desk-demo.tanglement.dev)**

The scanner, its findings and its repositories are invented.

![Four of six checks fail for the first version of a connector](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/scanner-connector-proof-desk/docs/screenshot.png)

## Try it

1. Read the red box and press **Go to the first failing check**. With the usual first guess for a key, the second run would open 50 duplicate tickets and close 68 that nobody has shown to be fixed.
2. Press **Find a key that holds**, then **Use this key** on the first line. The duplicates are gone.
3. Under **Nothing is closed unseen**, choose **Close it only if its target was scanned**. One repository timed out, so its 18 findings stay open.
4. Translate `BLOCKER`, a severity that only the second export holds, and tick **Mask secrets before a ticket is written**.
5. With the key from step 2 in use, all 6 checks pass. Press **Save connector.py** and **Save spec.json**.

## What it does

| Part | What it does |
|---|---|
| Verdict | What run 2 would do to the customer's tickets, in numbers |
| Checks | Each with its evidence and the setting that repairs it |
| Hand it over | The connector file, its spec and a note for support, once the checks pass |
| What a model is shown | The outline of the export that a model gets |
| Use your own exports | Two runs of your scanner in JSON, SARIF or CSV |

## How the AI is kept honest

- **The model proposes, the replay decides.** A model may suggest the field mapping, the severity translation and a key, which you try with one button. The same six checks run on its proposal as on the one made by rules. They prove the two exports given, not later ones.
- **It is shown the outline and not the findings.** It gets field names, counts and the shape of one value for each field, with letters turned into a and digits into 9. Severity values are sent as they are when they are few, short and hold no known secret pattern.
- **Names it makes up are refused.** A field, severity or key that is not in the export is left out, the rules' choice stays, and the page lists the refusal.
- **Without a model it still works.** When no address is set, the call fails or the day's calls are used up, rules match the field names and the page says so.

![All six checks pass after the key, the closing rule, the severity and the masking are repaired](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/scanner-connector-proof-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser holds both exports] --> A[FastAPI]
  A --> P[propose.py: model or rules]
  P -.->|outline only| M[OpenAI-compatible endpoint]
  A --> V[prove.py: which finding is which, six checks]
  V --> E[engine.py: the connector]
  E -->|same file| H[connector.py for the customer]
```

## Stack

| Layer | Choice |
|---|---|
| Connector | Python 3.11, standard library only |
| Server | FastAPI, Uvicorn, Pydantic, httpx |
| Page | TypeScript, React 19, Vite |
| Tests | pytest for the connector, checks and server, Vitest for the page's logic |

## Run it

Needs Docker, or Node 22 and Python 3.11 for the tests. Then open http://localhost:8080 in a browser.

```bash
docker build -t scanner-connector-proof-desk .
docker run -p 8080:8080 scanner-connector-proof-desk
```

The tests:

```bash
pip install -e ".[dev]"
pytest -q
cd web
npm ci
npm test
```

For a model, set `LLM_GATEWAY_URL`, `LLM_MODEL` and, if needed, `LLM_API_KEY`.

## Technical details

- **How it knows a finding is the same:** findings with the same rule and target are paired when at least 70% of their steady fields agree. Row ids and run times are left out, because their values do not come back. This is a judgement, so read the examples it shows. Two exports with no finding in common fail the check.
- **The connector file:** `connector.py` is `engine.py` as it ran in the replay. It keeps its state in one file and saves it after the actions are printed. An export sent again opens and closes no further ticket. An older export is refused if the scanner writes a date into it.
- **Privacy:** exports are checked in memory and not written to disk. The page holds them until it is closed.
- **Limits:** 3000 findings in each export and 6 MB for both together, in one list; a file with several lists of findings is refused. In SARIF the file stands in for the repository. Secrets are found by five known patterns, so others can slip through. The connector prints ticket actions; sending them to a ticket system is not included.
- **Tests:** the sample was built with a known answer, and the pairing is compared with it. Cut-off exports, a failing model and visitors at the same time are tested too.
