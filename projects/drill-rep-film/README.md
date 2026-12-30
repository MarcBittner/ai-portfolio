# Drill Rep Film

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://drill-rep-film.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A student athlete films a drill set and the coach cannot watch every film. This phone web app marks the
reps from movement in the video, has the athlete or a partner score each one against the coach's
checkpoints, and sends the coach the numbers and the one thing to work on. The video stays on the phone.

**Live demo: [drill-rep-film.demo.tanglement.ai](https://drill-rep-film.demo.tanglement.ai)**

All athletes, scores and the sample film are made up. It is a web app that runs in a phone browser, not an
App Store or Play Store build.

![Sample film with six marked reps, the scoring buttons, the set's result and the coach list](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/drill-rep-film/docs/main.webp)

## Try it

1. Open the live demo and press **Guided tour**, or go on by hand.
2. Press **Load sample film**. Six reps are marked. Then **Fill sample scores** and **Finish set**.
3. Tick **No signal**, change a score and press **Finish set**: the set waits on the phone. Untick it and the set is sent once.
4. Pick **Basketball**, or press **Record a set** and film your own.

## How it works

- **Rep finder** (`static/reps.mjs`): the phone samples the film 8 times a second, compares each frame with the one before and marks each burst of movement. It does not recognise a ball, a body or a technique; the athlete removes a wrong mark and adds a missed one.
- **Scoring** (`core.py`): the server checks every rep against the drill (outcomes, checkpoints, order, inside the film) and computes the score, best streak, change against the last set and the most missed checkpoint.
- **Sending** (`static/outbox.mjs`, `store.py`): a set waits on the phone until the server has it. Each carries its own id, so a second send adds nothing and a different set under the same id is refused.
- **Privacy**: no video, name of a real person or account. Each browser sees only its own sets.

## Limits

Sets are held in memory and are gone when the server restarts. There is no sign-in: the coach view shows the
sets of the same browser. A native app would use the platform camera and could track the body with an
on-device pose model; neither is here.

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/uvicorn drill_rep_film.api:app --port 8040
.venv/bin/pytest -q && node --test tests/reps.test.mjs
```

FastAPI and Pydantic on the server; the page is plain JavaScript modules with no build step.
