# journey-slo-release-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://journey-slo-release-gate-demo.tanglement.dev

![release gate and error budget screen](docs/screenshot.png)

A bank's application team wants to release often without breaking the path customers care about: sign in, pass the second factor, see the account summary. This page decides whether a build may go out, pages on-call when customers start failing, takes the release back, and tells the app owner what happened in plain words. The bank and all data are invented.

## Try it

1. Press **Reset the day**. All four journey steps are healthy and nothing is paging.
2. Under **4.12.0**, press **Run release gate**. It is blocked: the slowest requests got 35% slower.
3. Under **4.12.1**, press **Run release gate**. It is blocked because nobody has tried the rollback. Press **Rehearse rollback**, then **Run release gate** again. It passes.
4. Press **Send traffic to green**. Account summary turns red, on-call is paged on error budget burn, and the ServiceNow event appears with its runbook link.
5. Press **Roll back to blue**, then **Write blameless review**. The page clears, the DORA figures change and the review lists three backlog items.

## Why it is built this way

- Objectives start at the customer's journey, not at CPU. They live in one YAML file, so non-production and production get the same targets.
- On-call is paged when a long and a short window both burn the budget fast. One bad five minutes does not wake anyone.
- The screen and the pipeline job call the same gate function, so a build cannot pass in one place and fail in the other.
- A passed gate is not a promise. Release 4.12.1 passes and still fails under real load, which is why the old version stays ready to take traffic back.

## Technical details

- Python 3.11, FastAPI (`/docs`), one plain HTML and JavaScript page. No database: each visitor gets a day held in memory.
- `src/journeygate/slo/account-access.yaml`: journey, objectives, burn alerts (14.4x over 1 h and 5 min, 6x over 6 h and 30 min, 1x over 3 days and 6 h) and gate rules.
- `python -m journeygate gate evidence.json` exits 1 on a blocked build. `python -m journeygate dynatrace` prints one SLO settings object per objective and stage.
- `src/journeygate/gitlab-ci.yml`: synthetic, rollback rehearsal, gate, then a manual switch to green.
- Tests (pytest): quiet day and single spike do not page, the full gate to review path, visitors do not share state, the pipeline exit codes.
- Not included: a real Dynatrace tenant or ServiceNow instance (the objects follow their field names and are not sent or validated), real synthetics, sign-in.

```sh
docker build -t journey-slo-release-gate . && docker run -p 8080:8080 journey-slo-release-gate
```
