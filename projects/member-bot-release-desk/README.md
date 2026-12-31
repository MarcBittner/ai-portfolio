# Member bot release desk

A support bot for a made-up pet wellness plan answers from the member's own claims and benefits. This tool tests a
change to the bot against a golden set, traces each failure to a cause and holds the release when something got worse.

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://member-bot-release-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

All members, pets, claims and articles are invented. No AI model is called: keyword rules and reply templates stand in
for a prompt, so every run repeats exactly. A model-backed bot would plug in at `engine.answer`, behind the same tests.

## What it does

| Part | What you can do |
|---|---|
| Ask | Ask as one of four members, of the production bot or your candidate, and read the trace |
| Settings | Change data source, claim choice, missing-data behaviour, hand-off list, keywords and templates |
| Gate | Run 18 cases (plus yours) on candidate and production; hold on a regression or an unsafe reply |
| Cases | Turn a question into a new test |
| Report | Automation rate, accuracy, escalation and open failures as plain text |

A hand-off carries a helpdesk ticket: group, priority, tags and a note for the agent with the member's data. It is
shown on the page only; nothing is sent to any helpdesk.

## Limits

- 18 cases are a sample, not proof that the bot is right.
- Satisfaction scores need real member ratings; none are shown.
- Routing is by keyword, so it misses wordings nobody listed.

## Run it

```bash
pip install -e ".[dev]" && pytest -q
PYTHONPATH=src uvicorn botdesk.api:app --port 8080
```
