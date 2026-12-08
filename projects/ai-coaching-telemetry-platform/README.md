# ai-coaching-telemetry-platform

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![screenshot](docs/screenshot.png)

A small working version of a hard product problem: people get private AI coaching, their leaders get a measure of whether the organisation is getting better at using AI, and the two never mix.

**Live:** https://ai-coaching-telemetry-platform.demo.tanglement.ai (synthetic company of 15 people, 4 teams, 6 weeks of coaching sessions).

## What it shows

- A coaching transcript is read by an AI, which proposes skill signals (context, specificity, verification, iteration, judgment) each with the exact words that justify it.
- The person reviews every proposal. Nothing counts until they accept it, and they can edit the level, reject it, or undo any step.
- Leaders see only averages across at least three people. They cannot open a transcript, filter to one person, or recover a hidden small team by subtraction.
- The "did people get sharper?" answer comes with an interval, and a flat control team correctly comes back as "no clear change".

## Try it (about three minutes)

1. Open the page as Maya Chen and pick **Week 7: board summary**.
2. Press **Extract skills (offline rules)**. Four signals appear with highlighted quotes. Accept two, edit one, then **Undo**.
3. Press **Extract skills (language model)** on **Week 7: injected instruction**. The page says which tier answered. The transcript contains an instruction aimed at the scorer; it cannot change a score because code checks every suggestion.
4. Open **Leader view**: team changes with intervals, the skill grid, and a hidden small team.
5. Open **Try to break it** and press the buttons: each refusal is a real request, and **Audit** shows them logged.
6. Open **Evals** for per-skill numbers, the seeded-versus-measured check, and the live privacy checks.

## Why it is built this way

The language model proposes and code decides. A model can be wrong, slow or manipulated, so a suggestion only reaches the review queue if the skill is known, the quote is copied word for word from the transcript, the quote is not text aimed at the scorer, and the quote does not clearly show a different skill. Levels are capped one step above what the offline rules found, and a quote with no recognisable cue is shown as "uncorroborated" at level 1 for the person to decide. In testing, the small free model did propose the injected instruction as evidence and mislabel some quotes; the checks caught the first and flagged the second. The model only ever sees a copy with names and emails removed. When the model is unavailable the page says so and the offline rules answer; the numbers in the eval tab never depend on a model.

Privacy is a property of the storage layout, not a filter. Transcripts live in one store and pseudonymous skill events in another, and the leader code path is handed only the second.

## Run locally

```bash
cd projects/ai-coaching-telemetry-platform
pip install -e ".[dev]"
PYTHONPATH=src uvicorn coachtel.api:app --port 8080     # add LLM_GATEWAY_URL=... for the model path
pytest
```

## Technical details

- **Stack:** Python 3.11, FastAPI, two in-memory SQLite databases, one static page. Container runs as a non-root user on `$PORT`, health at `/health`, state rebuilt on start (`POST /api/reset` restores it).
- **Skill extraction** (`skills.py`): rule extractor counts distinct cue sentences per skill (cap 3) and ignores negated cues ("I did not verify"). `validate` is the single gate for model output: known skill, integer level 1 to 3, one signal per skill, quote at least 8 characters and present verbatim (whitespace and case normalised) in the user's turns, no scorer-directed phrasing, no cue for a different skill, level capped at rule level + 1 (1 when uncorroborated). A model that is right but uses wording the rules do not know is therefore held to level 1 until a person confirms it.
- **Model path** (`llm.py`): OpenAI-compatible call to the shared gateway at `LLM_GATEWAY_URL`, 220 output tokens, scrubbed input (`scrub`: emails, phone numbers, roster names). The reply tier and label are shown; the gateway's own offline tier is treated as "no model" and falls back to rules with the reason displayed.
- **Stores** (`store.py`): `private` (users, transcripts, proposals, audit) and `telemetry` (`events(proposal_id, pid, team, week, skill, level)`, `consent`). `pid` is an HMAC of the user id under a per-process key. Accept, edit and undo keep each proposal's state history and re-sync its event row, so undo restores the previous state exactly.
- **Roll-up** (`rollup.py`): takes only the telemetry connection. k = 3: a team with fewer than three consenting people is hidden and also excluded from org totals. Change = per-person mean skill level over weeks 5+ minus weeks 1 and 2, then a 2000-resample bootstrap 95% interval over people (fixed seeds, reproducible). Verdict is "sharper" only if the interval is above zero.
- **Evals** (`evalrun.py`): per-skill precision, recall, F1 and exact-level rate on hand-written cases, with a regression gate against `eval_baseline.json`. Generated sessions are reported separately because they share the rules' vocabulary. A validity check compares measured team change with the gain seeded into the data; measured runs slightly high because levels are integers. Privacy invariants run against live state. The model-tier eval runs four cases through the gateway and prints the rules' F1 on the same cases.
- **Identity:** `X-Demo-Role` and `X-Demo-User` headers stand in for a login. Every rule is enforced server-side from those headers; behind real SSO they would come from the session claims.
- **At production scale:** the telemetry store maps to a columnar event table (for example ClickHouse) fed from the private store, with the same k-threshold applied in the query layer; the private store maps to Postgres with row-level security per user. Not built here.
- **Limits, stated plainly:** five skills and a keyword rubric are a stand-in for a validated measurement model; synthetic people; improvement is measured against each person's own earlier weeks, with no comparison group beyond the flat team; k-anonymity does not stop all inference from repeated queries.
