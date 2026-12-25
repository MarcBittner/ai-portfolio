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

Rules are shared by visitors until the server restarts. If someone was there before you, "Current city" may already be filled in step 2.

## What it does

- **Pick a form and a matcher** fills one of four sample forms with an old or a new matcher and shows the reason for each field.
- **Fix an underlying failure** adds a phrase to the list of words that a profile value answers to.
- **Regression cases** compares both matchers with the expected answer for each form.
- **Job-feed pipeline** cleans repeated sample listings and removes duplicates.

## Why it is built this way

- **Each decision carries its reason.** A row shows the signal and the phrase that matched, or why the field was left empty. It explains what the rule did, not whether the rule is right.
- **Some fields are skipped on purpose.** Words such as company, referrer and pronouns stop the matcher, so your own name does not land in "Company name". The list is short. In a trial, "Emergency contact phone" was filled with the applicant's own number.
- **A missed field and a wrong fill are counted apart.** The regression table has a column for each, because an empty field is easy to see and a wrong one is not. It covers the four sample forms only.
- **A new rule takes effect at once.** It goes into the table that the matcher reads, and the next fill uses it. It is lost on restart, and nobody reviews it before it applies.

![The regression table after the missing rule was added](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/form-autofill-failure-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  F[Four sample forms and a profile] --> M[Matchers v1 and v2]
  S[Synonym table] --> M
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

- **Matching:** `matcher.py` reads the label, `aria-label`, placeholder and name of a field. An `autocomplete` hint wins over the other signals and over the skip list. For a dropdown, the value must be one of the options or a known country alias.
- **No model:** both matchers are written rules.
- **Pipeline:** the listings are six built-in samples repeated 200 times, so the fetch stage does not call any site. Two listings count as the same when title and company match, even if the city differs.
- **Feedback:** **wrong fill** on a row stores the form and field, and `/api/metrics` shows the count. It does not change a rule.
- **Browser extension:** `extension/` holds a small content script that is meant to use the same synonym table. It does not work yet. In a test browser its request was blocked, because the server sends no cross-origin permission.
- **Privacy:** the page fills a fixed sample profile and does not ask for yours. There is no sign-in.
- **Tests:** the matcher, dropdown mapping, skipped fields, the rule step, the pipeline and feedback. The extension has no tests.
- **Not included:** your own forms, real job sites, saved rules and a database.
