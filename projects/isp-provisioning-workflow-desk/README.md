# Provisioning workflow desk for an internet provider

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://isp-provisioning-workflow-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

When an internet provider moves to a new operations platform, each install, suspension and
upgrade becomes a workflow that has to cope with old and new equipment. This tool lets you
change that workflow, dry run it on sample lines, see who would be left billed, offline or half
set up, and hand the requirements to engineering.

**Live demo: [isp-provisioning-workflow-desk.demo.tanglement.ai](https://isp-provisioning-workflow-desk.demo.tanglement.ai)**

The network, the subscribers and their faults are made up. Nothing talks to real equipment, and
the rules are fixed: no AI model.

## Try it

1. Press **Take the tour**, or go straight to **Run on 10 subscribers**.
2. Press **Apply this fix** until no subscriber is left broken.
3. Switch a discovery fact, such as whether the old DSLAM has an API, and run it again.
4. **Copy requirements** takes the handover text with you.

## How it is built

`src-ts/engine.ts` holds the workflow model, the dry run and the handover text; `src-ts/ui.ts`
draws the page. `npm run strip` writes the browser files by blanking the types out, and the test
fails if they are stale. FastAPI only serves the files: everything runs in the browser.

```
npm install && npm run typecheck && npm test
pip install -e ".[dev]" && pytest -q
uvicorn desk.api:app --app-dir src --port 8080
```
