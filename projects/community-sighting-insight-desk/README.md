# Sighting insight desk

Members of a made-up cyber-defence community report what they saw. Code extracts indicators, groups
sightings that share one, and writes an insight whose every sentence cites its sightings. A person
approves it before its indicators reach the block list. All data is synthetic. An independent
portfolio demo.

Live: https://community-sighting-insight-desk.demo.tanglement.ai

## What you can do

- Read each insight and tap a cited id to see the sighting behind it.
- Approve or reject; only approved insights feed the block list, and only indicators two reporters saw.
- Add a sighting: a changed insight goes back to review.
- Draft a summary with a model, or write one; unsupported sentences are refused.

## Technical details

React 18 front end (vendored production build, no build step), FastAPI back end, no storage: added
sightings and decisions stay in the browser. Grouping is union-find over shared indicators;
confidence counts distinct reporters. The check refuses a sentence that cites nothing, cites another
cluster, names an indicator its sources do not contain, or states a number the data does not support.
It does not judge whether free wording is true. A model draft goes through a shared model gateway;
without it the rule-built summary is used.

    pip install -e ".[dev]" && pytest
    uvicorn sightdesk.api:app --app-dir src
