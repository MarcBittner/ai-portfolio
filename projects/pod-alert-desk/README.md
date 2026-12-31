# Pod alert desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pod-alert-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)

An alert fired and you are first on it. This shows the pods, events, log and release behind it, names the likely
cause and the severity, lets you try a fix, and writes the status update.

**Live demo: [pod-alert-desk.demo.tanglement.ai](https://pod-alert-desk.demo.tanglement.ai)**

All services, alerts, members and numbers are made up. Nothing runs on a real cluster; actions are simulated.

## Try it

1. Press **Guided tour**, or pick one of five alerts.
2. Press **Read the evidence** for the cause, the lines it rests on, the severity and the clock.
3. Try an action. Some fix it, some only hold for a while, some make it worse.
4. Write the update. It is refused with a gap, or with a member id or card number in it.
5. Replay a week of a noisy monitor under another rule.

## How it works

- `triage.py`: ordered rules over pods, events, log and release age; masks card numbers and member ids; a table of what each action does for each cause.
- `notes.py`: the status update, the review draft and the replay of a monitor rule.
- `api.py`: FastAPI. Nothing is stored.

The rules know the failures in `triage.py` and no others. The severity clock is an invented table.

## Run it

```bash
pip install -e '.[dev]'
pytest && ruff check .
uvicorn alertdesk.api:app --port 8080
```
