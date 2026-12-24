# Agency Data Onboarding Workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agency-data-onboarding-workbench-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When a corrections agency sends its records, each office has its own columns, date styles and
status codes. This app turns two such files into one clean list of people, and tells the agency
which rows it has to sort out itself.

**Live demo: [agency-data-onboarding-workbench-demo.tanglement.ai](https://agency-data-onboarding-workbench-demo.tanglement.ai)**

All agencies, people, dates and record numbers are invented.

![Two agency files turned into one list, with findings for the agency](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agency-data-onboarding-workbench/docs/main.webp)

## Try it

1. Press **Run the sample files**. Twelve rows from two agencies become eight people, with three groups of repeated records and four findings.
2. Read the table of findings. One birth date is impossible, two status codes are unknown, and one start date is missing. Each line names the file, the row and the record.
3. Press **Treat State A sentences as months**. This changes one number in the settings, so sentences given in years are read as months. The list of people near release grows from one name to two.
4. Press **Break State B config (wrong ID column)**. The second file is left out, and a finding marked "blocker" names the column that is missing.
5. Edit either file or its settings in the text boxes and press **Run onboarding** to see your own case.

## What it does

| Part | What it does |
|---|---|
| Findings for the agency to resolve | Lists each value the app could not read, with file, row and record |
| Duplicate groups | Shows records that look like one person, and whether their start dates agree |
| Nearing release | Lists people in custody with 12 months or less left, by a simple estimate |
| Unified records | Shows the combined list, one line per person, with the records behind each line |
| Step 0: scoping with the agency | Shows example constraints to settle before the first file arrives |
| Field notes | Shows which differences between agencies became settings instead of code |

## Why it is built this way

- **A new agency is a settings change.** Columns, date styles, status codes and the length unit of a sentence sit in one block of settings per agency. The limit is the shape of the file: it has to be delimited text with one row per record.
- **An unknown status code becomes a finding.** The app does not guess what `XX` means. The record stays in the list as "unmapped" until the agency decides. The app trusts the code list it is given, so a wrong entry there passes without a warning.
- **Repeated records are grouped, with their sources kept.** Records match on last name, first word of the first name, and birth date. A typing error in the name splits one person in two, and two people who share all three are joined. That is why the group is shown for review.
- **The release estimate shows its assumption.** It is the start date plus the sentence length. It ignores credits for good conduct, so do not act on it.
- **A file that does not match its settings is stopped.** The app checks the ID, birth date, start date and status columns first. It does not check the name and sentence columns, and a wrong name there ends in a server error.

![Duplicate groups with a start date conflict](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agency-data-onboarding-workbench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Agency files] --> N[Read rows by agency settings]
  C[Settings per agency] --> N
  N --> X[Findings]
  N --> D[Group repeated records]
  D --> U[Unified list]
  U --> E[Release estimate]
  X --> P[Browser page]
  U --> P
  E --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI |
| Page | One static HTML file |
| Data | Files are read per request, no database |
| Settings | One JSON block per agency, editable on the page |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or newer. No keys and no database.

```bash
pip install -e ".[dev]"
uvicorn onboard.api:app --port 8080
```

Open port 8080 on your machine. Run the tests with `pytest -q`.

## Technical details

- **Privacy:** files are sent to the server, processed in memory and returned. The app does not save them. There is no login, so do not paste real records into a public copy.
- **Order of trust:** a combined line shows the values of the first record in its group. The other records are listed by number, not merged field by field.
- **Conflict note:** the duplicate table compares start dates only. Records it calls "identical on every field" can still differ in status, place or sentence length.
- **Fixed date:** the release estimate counts from 1 December 2026, so the sample gives the same result on any day.
- **People without a birth date:** they are not grouped with others, because the match needs one.
- **Limits:** there is no size limit on the files, and a file without settings gets an error message instead of a guess.
- **Tests:** six tests, all passing, cover grouping, bad values, the release estimate and the web call.
- **Not included:** a connection to an agency system, user accounts, and a way to save a decision on a finding.
