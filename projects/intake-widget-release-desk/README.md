# Intake widget release desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://intake-widget-release-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

An embeddable patient intake widget, the clinician queue behind it, and a check that says whether a
change to their shared contract can ship without breaking the teams that depend on it.

**Live demo: [intake-widget-release-desk.demo.tanglement.ai](https://intake-widget-release-desk.demo.tanglement.ai)**

The clinic, patients, teams and partner system are made up. Do not enter real health information.

## Try it

1. Press **Take the tour**, or go tab by tab.
2. **Patient widget**: fill with a made-up patient and send it. A red-flag symptom is marked urgent.
3. **Clinician portal**: open a visit and send it to the partner. The first try times out; the retry delivers once.
4. **Release check**: rename a field, check it, then add the compatibility shim.

`/partner` shows the same widget mounted by another page with `IntakeWidget.mount(element)`.

## How it works

- Python, FastAPI, SQLite with ordered migrations. Each browser session sees only its own rows.
- A submit carries an idempotency key, so a repeated request makes one visit.
- The release check validates each sender's payload against the proposed contract and replays the stored
  visits to each reader. A field a reader needs, or a value it cannot handle, blocks the release.
- The widget and pages are React 18 (MIT, vendored), written without a build step.

## Limits

- Urgency is a short list of phrases, for the demo only. It is not clinical triage.
- No language model is called. The partner system is simulated.
- Data lives in memory and is lost at restart.

## Run it

```
pip install -e '.[dev]'
pytest
uvicorn releasedesk.api:app --port 8080
```
