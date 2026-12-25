# From a failing browser check to a status page update

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A website check starts failing at night. Someone must decide whether to wake a person, what broke, and what to tell customers. This app walks that path with rules in code, and lets a model only draft the words.

All the data is invented.

![The incident page with a failing check](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/uptime-incident-status-page/docs/main.webp)

## Try it

There is no live demo at the moment. Start the app with the commands under Run it.

1. The first situation is already selected: checkout breaks after a release. Press **Investigate**. The incident is confirmed in all four regions, an on-call chain is shown, and the release is named as the cause.
2. Press **claim it is fixed**, then **Publish**. The update is refused, with the reason. Try **leak internals** too.
3. Click the first situation again to reset, press **Investigate**, then **Publish**. The status banner changes.
4. Pick **Payments time out, and a deploy just happened**. The release is a red herring, and the advice is not to roll back.
5. Pick **One region fails twice**: nobody is paged. Pick **Sign-in fails now and then, no obvious reason**: the cause is not proven.

## What it does

- **The check**: a browser test script, its error, and the last eight minutes by region.
- **Root cause**: a score for a bad release, an outside provider and a certificate, with the evidence.
- **Status page update**: a draft you can edit and publish.
- **What customers see**: a mock public status page.
- **Does it hold up on noisy data?**: a table of seeded variants.

## How the AI is kept honest

- **A page has to be earned.** An incident needs 2 failures in a row in at least 2 regions. Limit: one region that stays down pages nobody.
- **A cause has to be proven.** A cause needs 4 points and each piece of evidence gives 2, so a release that merely came first is not enough. Limit: the evidence is written by hand for each situation.
- **The model writes, code decides.** With the model box ticked, a draft summary that cites no evidence, or a note tag such as [E9] that does not exist, is replaced by the code's text. Limit: the words around a citation are not checked.
- **People pass the same text checks.** An edited update goes through the same rules before it shows. Limit: the rules match phrases, so "all good now" passes while checks still fail.

![The status page after publishing](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/uptime-incident-status-page/docs/after.webp)

The public text rules refuse an empty or over-long update, one that does not name the feature, listed internal terms, words such as fixed while checks fail, some time promises and words such as vendor.

## Architecture

```mermaid
flowchart LR
  Sc[Recorded check results] --> Conf[Confirm incident]
  Conf --> Cause[Score the causes]
  Cause --> Draft[Code or model draft]
  Draft --> Guard[Text checks]
  Person[Your edit] --> Guard
  Guard --> Page[Status page view]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python |
| Web server | FastAPI with Uvicorn |
| Input shapes | Pydantic |
| Page | One HTML file with its own script |
| Model | An HTTP gateway set by `LLM_GATEWAY_URL` |

## Run it

You need Python 3.11 or later. No model is needed.

```bash
pip install -e '.[dev]'
pytest -q
python -m pageline.evaluate
uvicorn pageline.api:app --port 8080
```

Then open the local address on port 8080.

## Technical details

**Privacy.** The services and data are made up. With a gateway set and the box ticked, the evidence notes are sent to it.

**Limits.** The browser scripts are shown as the thing being watched; the app replays recorded results and runs no browser. Paging is displayed and not sent. Publishing changes only your view of the page.

**Data.** Five situations are written in `scenarios.py`.

**Evaluation.** It builds 40 seeded variants of each situation, adding noise that differs by situation. It tests hand-written rules against generated noise, not real incidents.

**Tests.** `pytest -q` runs the engine, the text checks and the API.

**Not included.** No sign-in, no stored history, no real monitoring or alerting.
