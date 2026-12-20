# Agency data onboarding workbench

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Getting a government agency's records into a shared product usually means untangling files that look nothing alike. This demo takes two invented corrections-agency extracts (different delimiters, date layouts, name formats and status codes), turns each into one schema using a small per-agency config, and reports what the agency still has to decide.

## Try it (3 minutes)
1. Open the page and press **Run onboarding**. 12 rows become 8 distinct people.
2. Read **Findings**: an impossible birth date, status codes nobody documented, a missing start date. Each is a question for the agency, not a silent guess.
3. Read **Duplicate groups**: one person appears three times across two systems. They are grouped for review, not deleted.
4. In State A's config change `"multiplier": 12` to `1` and run again: the release estimates change, because sentence length is a config choice, not code.
5. Read **Scoping** and **Field notes**: how agency constraints became a plan, and how each one-off fix became a config key.

## Why it is built this way
- One config per agency keeps customer quirks out of the core code.
- Bad data becomes a finding with a row number, so the conversation with the agency's IT and records staff is concrete.
- Matching never deletes; conflicting duplicates are shown side by side.

## Technical details
Python 3.11, FastAPI, pydantic, stdlib `csv`/`datetime`; no database, no external calls, all data invented. `src/onboard/pipeline.py` holds normalize, dedupe and the release estimate; `samples.py` holds the extracts and configs. Tests: `pytest` (ruff clean). Container: `Dockerfile`, `GET /health`.
