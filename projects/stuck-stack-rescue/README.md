# Get a stuck CloudFormation stack moving again

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://stuck-stack-rescue-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

Sometimes a cloud release fails and undoing it fails too. Then nothing can be released until somebody
decides which parts to repair and which to give up on. This app reads the event log, suggests that decision
part by part, predicts what will happen, and checks that the next release will not hit the same wall.

**Live demo: [stuck-stack-rescue-demo.tanglement.dev](https://stuck-stack-rescue-demo.tanglement.dev)**

All stacks, accounts and events are invented. The app never contacts AWS.

![A stuck stack with a decision for each red resource and the command to run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stuck-stack-rescue/docs/screenshot.png)

## Try it

1. The page opens on **parcel-map-prod**, stuck in `UPDATE_ROLLBACK_FAILED` with six red resources. The advice: skip 2, repair 1, leave 3 alone.
2. Press **Skip everything red**, then **Dry run**. The answer is **AWS would refuse it**: three of the six may not be skipped.
3. Press **Use the plan**, then **Dry run**. It **Would get stuck again** on **TileExporter**, because its old build is missing.
4. Tick **Repaired** on TileExporter and press **Dry run**. The rollback would finish. The page lists what would run the old release and what would stay on the new one.
5. Press **Check next deploy**. It is blocked on four settings. Press **Apply the correction** and it says **Clear. The template matches what runs.**

## What it does

| Part | What it does |
|---|---|
| Red resources | A decision, a reason and the next step for each one, with AWS's own message |
| The command | `continue-update-rollback` with the right names, and a shell runbook to download |
| The other ways out | Retry, skip more, or delete the stack, each with its likely result |
| What production would run | Old or new release for each resource, and what to check |
| Can the next deploy go out? | Compares the next template with what runs, and writes the correction |
| Paste your own | The same for your events and templates |

Two more examples: a launch template deleted by hand, which needs two rounds, and a case where nothing should be skipped.

## Why it is built this way

- **Skipping is the last choice.** The database engine refuses to go back a version, so the database is skipped. A missing build, a lost permission or a daily limit can be solved, so those are repaired or waited for. You tick a repair yourself, because the app cannot see the account.
- **It follows AWS's rules for the skip list.** Cancelled resources, living nested stacks and logical IDs used in place of stack names are refused, each with the reason. The rules are the app's own copy.
- **It looks one round ahead.** If a deleted resource is still used elsewhere, the app says what will fail next. It needs the old template.
- **The rescue ends with the template.** A skipped resource no longer matches its template. The correction copies what stayed on the new release and what that depends on, and is read back before it is shown. If it cannot be written safely, the app lists the changes instead.
- **It says when it does not know.** A message without a rule is marked **Look first** and stays out of the plan. A reworded AWS message can end up there too.

![The next deploy blocked, with the correction for the template](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/stuck-stack-rescue/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|events, templates, dry runs so far| A[FastAPI]
  A --> E[Event reader]
  A --> T[Template reader]
  E --> R[Rules for each failure]
  T --> R
  R --> D[Dry run and options]
  D --> S[Runbook]
  D --> C[Template correction and deploy check]
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python 3.11, FastAPI, Pydantic, PyYAML |
| Front end | TypeScript, React 18, Vite |
| Output | Bash with AWS CLI commands |
| Tests | pytest, ruff, Vitest |

## Run it

Needs Docker.

```bash
docker build -t stuck-stack-rescue .
docker run -p 8080:8080 stuck-stack-rescue
```

Then open `http://localhost:8080`. The tests need Python 3.11 and Node 22:

```bash
pip install -e '.[dev]' && pytest -q
cd web && npm ci && npm test
```

## Technical details

- **Privacy:** the server keeps nothing. The browser sends everything with each request, so visitors do not share data and a server restart does not lose their work. Reloading the page does.
- **Input:** output of `describe-stack-events`, one JSON block per stack, up to 4 MB in one request. Templates in YAML or JSON are optional. Without them there is no correction.
- **The dry run is a prediction** from the events and rules. AWS has the last word.
- **Rules:** the decision comes from the text of the failure message. About twenty patterns are covered.
- **Runbook:** it stops if the stack has moved on or a repair check fails, and starts drift detection at the end. A repair without a check waits for Enter.
- **Tests:** the expected results for the three examples were worked out by hand. Other tests cover broken input, hostile text, a stack of 500 resources, and the runbook against a stand-in for the AWS CLI.
- **Not included:** calling AWS, change sets, stack sets and failed first creations beyond a line of advice.
