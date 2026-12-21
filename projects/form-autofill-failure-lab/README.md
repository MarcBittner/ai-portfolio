# Form autofill failure lab

Autofill breaks the moment one application form words a field differently: "Phone" on one form is "Tel" or "Mobile number" on the next, a country list says "USA" while your profile says "United States", and a field with no label at all gives nothing to read. This demo is a small, working version of the loop for fixing that: fill a form, see exactly why each field failed, fix the rule, and lock the fix in with regression cases.

## Try it (about 3 minutes)

1. Open the live page and pick **Plain careers form**. Fill rate is 100% with the new matcher (v2).
2. Switch to **v1 exact match**, then pick **Terse labels** and **Placeholder-only and select fields**. The old matcher fills almost nothing. Switch back to v2 and read the reason on every row.
3. On **Terse labels**, "Current city" is left empty (v2 does not know that wording). Click **Run regression**: it reports a failing case.
4. In step 2 of the page, add the rule "Current city" for `city`. The field fills, and the regression run turns green.
5. On **Ambiguous and hidden-meaning fields**, "Company name", "Referrer name" and "Pronouns" are skipped on purpose, and an unlabelled field is filled from its `autocomplete` hint.
6. Click **Run pipeline** for the job-feed pipeline: 1,200 listings (6 samples from three sources, repeated) become 4 after normalising and de-duplicating, with the time each stage took.
7. Mark any filled field "wrong fill" to send feedback; the count shows in `/api/metrics`.

## Why it is built this way

- Every decision carries its reason (`label 'mobile number' ~ 'mobile number'`, `autocomplete=email`, `no option equals 'United States'`), so a failure can be traced from the field in the browser to the rule in the backend.
- A missed field is a rule to add; a wrong fill is a bug to fix. The regression table counts both separately.
- `extension/` is a Manifest V3 content script that reads the same synonym table from the API, so the web app and the extension cannot drift apart.

## Technical details

- Python 3.11, FastAPI, a single static page in plain JavaScript, no database (state is in memory and resets on restart).
- `src/autofill/matcher.py`: v1 (exact) and v2 (normalised label, aria-label, placeholder and name signals, synonym table, autocomplete hints, skip list, select-option mapping with country aliases).
- `src/autofill/pipeline.py`: fetch, normalise, de-duplicate over three sample sources, timed with `perf_counter`.
- Endpoints: `GET /health`, `GET /api/forms`, `POST /api/fill`, `POST /api/rules`, `GET /api/regression`, `POST /api/feedback`, `GET /api/metrics`, `POST /api/pipeline`, `GET /api/ruleset`.
- Tests: `pytest` in `tests/`; each test guards one failure named in its title.
- Deploy: `Dockerfile`, listens on `$PORT`, 128 MB.
