# devops-roadmap-reliability-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://devops-roadmap-reliability-desk-demo.tanglement.dev

![quarter capacity and ranked roadmap](docs/screenshot.png)

One manager runs operations, database and cloud security engineering with one team. Each quarter they must decide what gets built, what waits, and whether production is safe meanwhile. This desk plans a quarter from real capacity and shows the on-call, incident and recovery picture next to it. The company and all data are invented.

## Try it
1. Read the top: 11 engineer-quarters, less on-call and run work, leaves 7.85 for the roadmap. Each initiative says **in** or why it waits.
2. Press **A compliance audit lands in the quarter**. The plan changes, and access cleanup is pulled in because the audit evidence work depends on it.
3. Press **Terraform change: tighten an IAM role used by the session API**. The delivery path shows which steps are still manual and which later work would remove them.
4. Press **Draft the operating brief** for a short summary of the plan and the open risks.
5. Press the first **Check this plan** button. The plan is rejected, with the reason.

## Why it is built this way
- On-call and run work come off the top, so the roadmap is only what the team can really do.
- Every discipline gets one funded item before the rest is ranked by value per effort.
- Code plans and checks. A model, if asked, only words the brief, and the brief is checked before it is shown.

## Technical details
- Python 3.11, FastAPI, one static page, no database.
- `engine.py` (capacity, plan, plan checks, environments), `ops.py` (on-call, alerts, incidents, recovery, delivery path), `narrative.py` and `llm.py` (brief and its check).
- Tests (pytest) cover capacity, plan rules in every scenario, rejected plans, recovery rules, the brief check and the API.
- Not included: links to real monitoring, ticketing or deployment tools.

```sh
docker build -t devops-roadmap-reliability-desk . && docker run -p 8080:8080 devops-roadmap-reliability-desk
```
