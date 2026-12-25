# Detection coverage roadmap

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://detection-coverage-roadmap.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A security team can list its alert rules and still not know which attacks would set one off.
This app replays a staged attack against each rule, shows the gaps, lets a model draft the
missing rule, and ranks what to fix next.

**Live demo: [detection-coverage-roadmap.demo.tanglement.ai](https://detection-coverage-roadmap.demo.tanglement.ai)**

The company, systems, people and events are invented.

![Coverage table with rules claimed and techniques proven by replay](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/detection-coverage-roadmap/docs/main.webp)

## Try it

The demo is shared, so press **Reset demo** first.

1. Read the top row. **Rules claimed** is 5 of 12 attack techniques, but **Proven by replay** is 3.
2. "Cloud audit logging disabled" is already picked. Press **Draft with AI**, read the checks and the SQL, then press **Approve and merge**. Coverage and the roadmap are worked out again.
3. Press **pinned to one actor**, then **Approve and merge**. The rule misses the same attack by someone else, and the merge is refused.
4. Pick "Withdrawal signed outside policy" and press **Use template (no model)**. The source is missing, so the check fails. Press **Onboard** beside the signing service (simulated), then draft again.
5. Press **Write leadership brief**. You get a short summary with the facts it was built from.

## What it does

| Part | What it does |
|---|---|
| Purple-team coverage | Marks each technique validated, broken, noisy, gap or blind |
| Draft a detection | A model or a template writes a rule, then the quality gate checks it |
| Roadmap | Ranks open work by risk weight per engineer day, including data onboarding |
| Security data catalog | Each log source with its delay, assumed monthly cost and status |
| Does the gate work | Runs good and deliberately broken rules through the gate |
| Audit log | A log of drafts, merges and onboarding |

## How the AI is kept honest

- **The model proposes, the gate decides.** Code sets the technique, source, owner and schedule of a drafted rule. The gate then checks the rule. The limit: the gate only knows the two staged attacks and one normal day.
- **A rule that matches one actor by name is refused.** The gate fails `actor` matched with `eq` or `in`. The limit: a rule that pins a resource name passes that check.
- **An empty name box or a failing gate stops the merge.** The server runs the gate again before it merges. The limit: the name field is prefilled and nobody is signed in.
- **Coverage comes from replay.** A technique counts when a merged rule fires on its staged attack and raises at most 3 alerts on normal traffic. The limit: this count does not replay the second attack.

![A draft pinned to one actor, failing two checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/detection-coverage-roadmap/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Drafter]
  D -->|if configured| M[Model gateway]
  A -->|brief| M
  A --> G[Quality gate]
  D --> G
  G --> Q[(SQLite in memory)]
  A --> P[Coverage and roadmap]
  P --> Q
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Pydantic, uvicorn |
| Replay | SQLite, a new in-memory database for each run |
| Rules | JSON files in `src/covroad/detections/` |
| Page | One static HTML file with inline script |
| AI | An optional model gateway, called over HTTP |
| Tests | pytest, plus a gate evaluation script |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/detection-coverage-roadmap
pip install -e ".[dev]"
pytest -q
python -m covroad.evaluate
uvicorn covroad.api:app --port 8080
```

Then open port 8080 on your machine. Set `LLM_GATEWAY_URL` to use a model. Without it, drafts and the brief come from templates and the page says so.

## Technical details

- **Seeded state:** one merged rule has stopped matching and another fires all day on normal builds.
- **Checks:** schema, data ready, fields present, no pinned actor, owner, severity and runbook, fires on the attack, fires on the second attack, quiet on a normal day.
- **SQL:** condition values are passed as parameters. Field names come from a fixed list.
- **Time to detect:** modelled from the source delay and the rule schedule, not measured.
- **Cost:** a monthly figure, from GB a day, an assumed price per GB and 30 days.
- **State:** held in memory and shared by visitors. A restart or **Reset demo** restores it.
- **Privacy:** there is no sign-in. When a model is called, the server passes the gateway a visitor id taken from the request.
- **Limits:** twelve techniques and a small synthetic baseline. Alert counts show the gate working, not real volumes.
- **Not included:** real log sources, a saved history, user accounts.
