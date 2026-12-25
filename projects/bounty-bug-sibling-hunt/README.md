# Bounty bug sibling hunt

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bounty-bug-sibling-hunt-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A researcher reports a bug in one tool of an AI assistant: it let one company read another company's document. The team fixes that tool and closes the report, but the same mistake sits in other tools. This demo is for the security engineer who has to find them. It turns the fix into a detection rule, attacks each tool to see what the rule misses, repairs the leaks and checks waiting pull requests for new copies.

**Live demo: [bounty-bug-sibling-hunt-demo.tanglement.dev](https://bounty-bug-sibling-hunt-demo.tanglement.dev)**

The tools, companies and reports are invented.

![Seven agent tools still leak after the reported bug was fixed, and the first rule catches one of them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bounty-bug-sibling-hunt/docs/screenshot.png)

## Try it

1. Read the headline: 7 other agent tools still leak, and the rule catches 1 of 7. The open tool, **forward_thread**, shows the stolen mail and why the rule missed it.
2. Press **Turn on merge check**. It is refused, and the message names the 6 leaks the rule misses.
3. Press **Widen the rule**. It now catches 7 of 7. A box lists each change with its reason, and says whether a model or a plain search chose it.
4. Press **Fix caught leaks**. The seven tools read **Fixed**. In **forward_thread** the changed line is green and the same attack is refused.
5. Press **Turn on merge check** again. Under **Pull requests waiting**, #2291 can merge, and #2294 and #2297 are blocked. Press **Push the safe read** on #2297, which had brought the reported bug back, and it can merge.

**Reset sample data** takes you back to the start.

## What it does

| Part | What it does |
|---|---|
| Agent tools | Shows for each tool what the rule says and what the attack got |
| Why the rule missed it | Names the changes the rule needs to catch that tool |
| Read as the user instead | Fixes one tool, attacks it again and keeps the fix only if the attack fails |
| Pull requests waiting | Runs the rule on code that is not merged yet |
| The rule | Lets you switch its parts by hand and see what is lost |

## Why it is built this way

- **Attacks grade the rule.** A scan with no findings can mean safe code or a weak rule. Here each tool is run as a user of one company with an id that belongs to another, so a miss shows. This finds only leaks the attack can trigger.
- **An access check has to earn trust.** A check does not count if its answer is ignored, if it covers a different id, or if it asks about the agent instead of the user. A safe tool that checks in its own way is flagged too, and `quote_from_doc` is one.
- **A model may propose, code decides.** The model picks from a fixed list of ten changes. Its rule is used only if it catches the known leaks, flags no harmless tool that the plain search leaves alone, and tells the reported bug from its fix. The model's reasons are shown as written, not checked.
- **Fixed leaks stay as test cases.** While the merge check is on, an edit that makes the rule miss one of them is refused. A leak of a new kind needs a new case and maybe a new switch, written by a person.

![After the guided path: tools fixed, one pull request repaired and one still blocked because it checks the agent, not the user](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bounty-bug-sibling-hunt/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[React page] --> A[FastAPI app]
  A --> D[desk.py: one copy per tab]
  D --> S[scanner.py: the rule reads code]
  D --> K[attack.py: runs the tools]
  D --> M[ai.py: asks for changes]
  M -->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn |
| Page | React, TypeScript, Vite |
| Scanner | The `ast` module of Python |
| AI | An optional model gateway with a chat completions address |
| Tests | pytest, Vitest |

## Run it

Needs Docker. No key and no database.

```bash
cd projects/bounty-bug-sibling-hunt
docker build -t bounty-bug-sibling-hunt .
docker run -p 8080:8080 bounty-bug-sibling-hunt
```

Open http://localhost:8080.

## Technical details

- **Scanner:** it follows ids through variables, branches, loops and helper functions in the same file. It does not follow them across files, into nested functions or through `getattr`.
- **Attacked tools:** real Python functions in `src/siblinghunt/suite`, run against invented data in memory. The fix edits the flagged read so it uses the user's identity.
- **Model call:** set `LLM_GATEWAY_URL` to a gateway that takes `/v1/chat/completions` without a key. `LLM_MODEL` is optional. It gets the rule and the code of the missed tools. If it fails or stays silent for 15 seconds, the plain search answers.
- **State:** each browser tab has its own copy in memory. The server keeps the 500 used last, and a restart clears them.
- **Tests:** pytest covers the scanner, the attacks, the refused merge check, the fix, bad model answers and separate visitors. Vitest covers the headline, the next step and the order of the table.
- **Not included:** a link to a real code host or bounty platform, scanning of your own code, and sign-in.
