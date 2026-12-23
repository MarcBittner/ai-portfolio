# school-data-incident-sizing

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://school-data-incident-sizing-demo.tanglement.dev

![held attendance numbers and an alert with its root cause](docs/screenshot.png)

A group of schools reads its attendance numbers every morning, and families get phone calls because of them. One bad overnight file can make those numbers wrong without anyone noticing. This demo checks each night's load, keeps yesterday's figures on screen when a check fails, names where it broke, and counts who is affected. All data is invented.

The first load after a quiet spell can take about a minute.

## Try it

1. Open the page. The banner reads **Publish stopped**, and **Chronically absent students** is *held from yesterday*. Without the check it would have read 648 instead of 515.
2. Read the alert under the cards. It names the renamed code, 279 bad rows at 3 schools, and 133 families who would have been called for no reason.
3. Press **Apply fix and re-run**. The banner reads **All checks passed** and today's numbers are published.
4. In **Last night's problem** pick **One region's files were delivered twice**. Attendance without the check would have read 105.03%.
5. Pick **Two schools sent no file**. The alert shows 15 students who need a call and would have been missed.

## Why it is built this way

- Each number is defined once, in one SQL view. The dashboard and the alert read the same definition, so they cannot disagree.
- A failed check holds every figure, not only the one that looks wrong. Yesterday's number is old but true.
- The damage is sized by applying the fix to a copy of the load and comparing the results. That gives the count of students wrongly flagged, not just a count of bad rows.
- The transform counts an unknown attendance code as not present. That default is risky, so a check watches for new codes.

## Technical details

- SQL on DuckDB for the landing table, the transform, the semantic views and the three checks. Python 3.11 and FastAPI serve one HTML page.
- 1,800 invented students, 12 schools, 20 school days, built the same way on every run.
- Each request runs the whole load in memory, so visitors do not affect each other and nothing is stored.
- Tests: each fault fails only its own check, holds publishing, and after the fix gives exactly the clean numbers. Sizing counts match what was injected.
- Not included: SSIS, Spark, a cloud warehouse, scheduling, real alert delivery, sign-in. The ticket is text to copy, not a call to a project tracker.

```sh
docker build -t school-data-incident-sizing . && docker run -p 8080:8080 school-data-incident-sizing
```
