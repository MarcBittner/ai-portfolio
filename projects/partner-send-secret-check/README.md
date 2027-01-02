# May this file go to an outside partner?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://partner-send-secret-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineer wants to send a test report to a supplier today. The head of IT has to answer for what leaves the firm. This page says yes, no or ask someone, marks the passages that give away how the product is made, and names who can allow it.

**Live demo: [partner-send-secret-check-demo.tanglement.dev](https://partner-send-secret-check-demo.tanglement.dev)**

The firm, people, partners, files and numbers are made up.

![A test report stopped for two marked passages](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/partner-send-secret-check/docs/screenshot.png)

## Try it

1. Press **Check this file**. The report is stopped for two passages, on page 7 and page 12. Below, the count says 11 secrets would have left, before 24.
2. Under **What counts as a process secret?** choose **Also every process word with a number near it** and press **Check this file** again. Fewer secrets leave (3), but 11 normal files are stopped.
3. In **The file to be sent** choose **Sensor readings for the coating partner**, choose the third setting and check. The first owner has left, so the question goes to the next person.
4. Press **Download the rule package** to take the rule away.

**Show me around** walks these steps. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Eight prepared files | Real .docx, .xlsx, .pptx and .csv files with sender and receiver |
| Answer and marks | May go, stopped or ask a person; each passage with its reason |
| Who can say yes | The process owner at that site, never the sender or someone who left |
| Message | What the engineer reads, three sentences at most |
| Downloads | The chosen file, the rule package, PowerShell for the third setting |

## The count

The figures come from a second set of 60 made-up files, 26 of them holding a secret. A separate AI session wrote them and their answers, and saw only the firm's facts, not the rule.

| Setting | Secrets that would have left | Normal files stopped |
|---|---|---|
| Only labeled Confidential | 24 | 0 |
| Also process word near a number | 3 | 11 |
| Also value with unit, near our names | 11 | 1 |

The third setting still lets 11 secrets out, and the page lists them.

An earlier blind set scored worse: 17 of 26 got out, mostly because people write "we" instead of the material's name. That set became the building set, and the figures above come from a new one.

## Why it is built this way

- **A secret is a number beside the right words.** The rule wants a value with its unit, a process word and one of our names (or "we", "our"), within 300 characters.
- **Published values are excused, carefully.** A sentence passes only when every value in it is in our patent list and it is about firing.
- **Tables are read with their headers.** Each value is joined to its column name, because a header can stand far above row 40. The page shows how many lines plain running text would miss. Purview may not do this.
- **Nothing unread counts as clean.** A scanned page goes to a person. A label is never lowered.
- **The receiver is checked too.** Agreement ended or for another project, free mail, a domain one letter off, an unapproved web assistant. A colleague inside is not stopped.

![The hidden sheet of a workbook, every row marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/partner-send-secret-check/docs/detail.png)

## Who runs it this way

Microsoft Purview, the data protection service of Microsoft 365, builds custom sensitive information types as a main element, supporting elements, a distance and a confidence level, and takes them as an XML rule package. Source: [Create a custom sensitive information type using PowerShell](https://learn.microsoft.com/en-us/purview/sit-create-a-custom-sensitive-information-type-in-scc-powershell). This address could not be opened while building; what is said here rests on search result excerpts. So the package was not validated against its schema. Compare with [Test-DataClassification](https://learn.microsoft.com/en-us/powershell/module/exchange/test-dataclassification) in a test tenant first.

| Purview does itself | Our own lookup |
|---|---|
| Pattern, label, outside or inside, block, notice to the file's owner | Process owner by site, agreement by project, published values, headers beside table values |

## Architecture

```mermaid
flowchart LR
  B[One page] --> A[FastAPI]
  A --> E[extract.py: read the file]
  E --> C[check.py: lookups and answer]
  X[(rule_package.xml)] --> S[sit.py: our evaluator]
  S --> C
  F[(firm.json)] --> C
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Files and rule | zipfile, csv, xml.etree, re |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11.

```bash
cd projects/partner-send-secret-check
python3.11 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
PYTHONPATH=src uvicorn sendcheck.api:app --port 8080
```

## Technical details

- **Privacy:** no upload, no typed text, nothing stored. Each request stands alone.
- **Limits:** values written in words, ratios without units and secrets with no cue about us slip through.
- **Data:** the count covers content and label, not receivers. The answers had no second review.
- **Assumption:** the 300 character window runs both ways from the number.
- **Left out:** uploads, sending, sign-in, a tenant connection, any AI model in the decision.
- **Main choice:** a rule file a tenant can take, not a model that judges the text. A model could not be uploaded as one.
- **At ten times the size:** owners and agreements would come from the directory and the contract system.
- **Law:** in the United States a trade secret needs reasonable measures to stay secret ([18 U.S.C. 1839](https://www.law.cornell.edu/uscode/text/18/1839), also not opened from here). Export questions go to a named person. This is not legal advice.
