# Onboard a new partner with a settings file

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://partner-onboarding-as-config.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)

A pet benefits program is sold through employers, and each benefits company sends its own member
file with its own column names and rules. This app treats those differences as one settings
file per partner, run by one program, and checks who is eligible.

**Live demo: [partner-onboarding-as-config.demo.tanglement.ai](https://partner-onboarding-as-config.demo.tanglement.ai)**

All partners, members and pets are invented.

![A partner file and its settings with the members checked below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/partner-onboarding-as-config/docs/main.webp)

## Try it

1. The first partner, Northfield, is already run. Read the member count, the rejected row and each product's answer.
2. Press **Harbor HR**. A different file layout runs through the same program.
3. Press **Cedar Partners**, then **Draft a config from this file**. If a field reads TODO, type its column name, then press **Run file through config** and **Activate partner**.
4. Under part 2 of the page, press the promote button on the v3 row. The decision log says it was refused, and why.
5. Press the one on the v2 row. With the approver "lee" it becomes the live version.

## What it does

| Part | What it does |
|---|---|
| Partner settings | A YAML file with the file layout, column names, renewal and eligibility rules |
| File run | Reads a delimited or nested JSON file and lists rejected rows with reasons |
| Eligibility | Says which products each member can have, and why not |
| Draft | Proposes a settings file for the Cedar sample from its column names and sample values |
| Prompt versions | Scores three versions of the drafting instructions and records promote decisions |

## How the AI is kept honest

- **A model's column pick is checked.** It is kept when the column exists, is not already used and passes a test on its first six values. The limit: the tests are simple, so a real column can fail them.
- **Business terms do not come from the model.** The draft writes fixed default eligibility and renewal terms, marked for editing. The limit: someone must still change them to match the contract.
- **A second person must approve a new version.** The approver name may not match the author's name. The limit: names are typed, with no sign-in.
- **Misreading some eligibility fields blocks a version.** A wrong column for hire date, employment, state or pet age stops the promotion. The limit: pet species is not on that list, and the score comes from fixed matching rules for each version, not from a live model, on four labelled layouts.

![The version table with a refused and a promoted decision](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/partner-onboarding-as-config/docs/after.webp)

A settings file is refused with a list of problems when a required field is left out or set to TODO, or
when it has an unknown section, field mapping, product or eligibility rule. A run can be
activated when it has rows and the rejected share, rounded to three places, is at most 0.2.

With no gateway set, the draft comes from the live version's rules, and the page says so. The
first live version compares header names with a short list, so for Cedar most fields are left
for you.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> D[Django views]
  D --> Y[Partner YAML files]
  D --> E[Engine: settings and file]
  D --> M[Mapping: versions and gate]
  M -->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, Django with no database, gunicorn |
| Settings | YAML read with PyYAML |
| Screen | One HTML page with its script inline |
| Model | A gateway with a chat completions interface |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/partner-onboarding-as-config
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]" gunicorn
pytest -q
gunicorn partnercfg.wsgi
```

The server prints the address to open. Set LLM_GATEWAY_URL before the last command to use a model.

## Technical details

- **Privacy:** there are no accounts. When you draft a config, the column names, two sample values of each and a random page id go to the model gateway.
- **State:** promote decisions are held in memory for the newest 500 page loads, and each log keeps the last 20.
- **Activation:** pressing **Activate partner** shows a message. Nothing is saved.
- **Dates:** eligibility is worked out as of 1 July 2026.
- **Limits:** a file is read up to 500 rows, and a request over 100,000 bytes is refused. Some malformed settings, such as an empty group section, cause a server error instead of a message.
- **Cost column:** an estimate from prompt length and an assumed price.
- **Not included:** real partner files, a database or sign-in.
