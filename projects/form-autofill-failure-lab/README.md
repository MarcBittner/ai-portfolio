# Form Autofill Failure Lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://form-autofill-failure-lab.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Autofill breaks when one job application form words a field differently: "Phone" on one form is
"Tel" or "Mobile number" on the next. This lab shows how that gets fixed. You fill a form, read
why each field was filled, skipped or missed, add a rule, and rerun the checks.

**Live demo: [form-autofill-failure-lab.demo.tanglement.ai](https://form-autofill-failure-lab.demo.tanglement.ai)**

The profile, forms and job listings are invented.

![A form filled by the new matcher, with the reason beside each field](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/form-autofill-failure-lab/docs/main.webp)

## Try it

1. Press **Terse labels, no names**, then **v1 exact match**. The old matcher fills 0% of the form.
2. Press **v2 normalised + synonyms**. The fill rate goes to 83%, and each row gives its reason. "Current city" stays empty.
3. Press **Run regression**. The page reports failing v2 cases, because of that one field.
4. Next to **Current city**, press **Add rule**. The field fills. Press **Run regression** again and the v2 cases pass.
5. Press **Run pipeline**. 1200 sample job listings come out as 4 unique ones, with the time of each stage.

Rules are shared by visitors until the server restarts. If someone was there before you, steps 2 to 4 can differ.

## What it does

- **Pick a form and a matcher** fills one of four sample forms with an old or a new matcher and shows the reason for each field.
- **Fix an underlying failure** takes a profile value and a phrase for a new matching rule.
- **Regression cases** compares both matchers with the expected answer for each form.
- **Job-feed pipeline** cleans repeated sample listings and removes duplicates.

## Why it is built this way

- **Each decision carries its reason.** A row shows the profile key and the rule that filled it, or why the field was left empty. It explains what the rule did, not whether the rule is right.
- **Some fields are skipped on purpose.** In the v2 matcher, words such as company, referrer and pronouns stop a fill that has no `autocomplete` hint, so your own name does not land in "Company name". The list is short. In a trial, "Emergency contact phone" was filled with the applicant's own number.
- **A wrong fill gets its own column.** The regression table shows expected, correct and wrong fills, because a wrong value is harder to spot than an empty field. It covers the four sample forms only.
- **A new rule needs no restart.** It goes into the table that the v2 matcher reads on each fill. Skip words still apply, and a phrase of 4 characters or fewer must match a whole label, `aria-label`, placeholder or name. The rule is lost on restart, and nobody reviews it before it applies.

![The regression table after the missing rule was added](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/form-autofill-failure-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  F[Four sample forms and a profile] --> M[Matchers v1 and v2]
  S[Synonym table] -->|v2 only| M
  A --> M --> R[Value and reason per field]
  A -->|add rule| S
  M --> G[Regression table]
  A --> P[Pipeline over sample listings]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file with its script inside and no build step |
| Data | Python constants, with new rules and feedback in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run from this folder.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn autofill.api:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Matching:** the v2 matcher in `matcher.py` reads the label, `aria-label`, placeholder and name of a field, while v1 compares the label and name. In v2, six `autocomplete` values written in lower case win over the other signals and over the skip list. For a dropdown, the value must be one of the options or a known country alias.
- **No model:** both matchers are written rules.
- **Pipeline:** the listings are six built-in samples repeated 200 times, so the fetch stage does not call any site. The duplicate key leaves out the city.
- **Feedback:** **wrong fill** on a filled row stores the form and field, and `/api/metrics` shows the count. It does not change a rule.
- **Browser extension:** `extension/` holds a small content script that is meant to use the same synonym table. It does not work yet. In a test browser its request was blocked, because the server sends no cross-origin permission.
- **Privacy:** the page fills a fixed sample profile and does not ask for yours. There is no sign-in.
- **Tests:** the matcher, dropdown mapping, skipped fields, the rule step, wrong fills in v2, the pipeline, feedback and the health check. The extension has no tests.
- **Not included:** your own forms, real job sites, saved rules and a database.
