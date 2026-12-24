# Compliance checks that run like tests

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://grc-controls-as-code-pipeline.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A team has to show auditors and customers that its systems are set up safely. This app tests
the settings of a release with code, blocks the release when serious tests fail, and drafts
wording from the results.

**Live demo: [grc-controls-as-code-pipeline.demo.tanglement.ai](https://grc-controls-as-code-pipeline.demo.tanglement.ai)**

All systems, results and controls are invented. Nothing here is a certification.

![The output of a blocked release and its failing checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/grc-controls-as-code-pipeline/docs/main.webp)

## Try it

1. Press **Payments API release 4.18**, then **Run the pipeline gate**. The log shows 10 failed checks and ends with exit code 1.
2. Press the row for T05, then **Draft fix note with model**. When a model answers, you see its note with the check result, or why it was rejected.
3. Press **Waive for 30 days**. That failure shows as waived, and 9 still block.
4. Open **Customer questionnaire** and press **Do you encrypt customer data at rest?**. The answer lists test results, including a failure.
5. Open **Test the tests** to see each test run against a good and a bad example.

## Screens

| Screen | What it does |
|---|---|
| Pipeline gate | Runs the tests on a sample release, shows the log, takes waivers |
| Customer questionnaire | Answers a security question from the test results |
| Frameworks | Counts requirements per framework by status, with a NIST family view |
| Test the tests | Runs each test against made-up good, bad and incomplete examples |
| Audit log | Lists recent waivers |

Three sample releases are written in the code, and one uses a federal profile that also requires FIPS-validated cryptography. Tests are mapped to SOC 2, ISO 27001, PCI DSS, HIPAA and NIST 800-53. The mapping is a short paraphrase, not an official crosswalk.

## How the AI is kept honest

- **Code decides what passes.** The gate comes from test results and waivers, and the yes, no or partly verdict from test results. The model writes wording only.
- **A fix note is checked, narrowly.** Its text must contain the resource's name. Another test id written like T04 is rejected. A wrong reason or owner can still get through.
- **An answer is screened for overstatement.** One that uses the words all, every, fully or always is rejected, and so is one that opens with the plain word yes, no or partly when that differs from the verdict. Other overstatements can get through.
- **A missing setting fails its test.** A resource that is left out of the list is not tested at all.

![A drafted fix note and the check on it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/grc-controls-as-code-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Web page] --> A[FastAPI service]
  A --> T[Control tests in code]
  T --> G[Gate and requirement status]
  T --> F[Facts for a note or answer]
  F -.optional.-> M[Model gateway]
  M --> C[Text checks]
  A --> W[Waiver log in memory]
  W --> G
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Service | FastAPI, served by Uvicorn |
| Page | One static HTML file with an inline script |
| Model | A chat completions gateway at `LLM_GATEWAY_URL`, called with no key and no model name |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/grc-controls-as-code-pipeline
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn gct.api:app --port 8080
```

Then open http://localhost:8080 in a browser. Set `LLM_GATEWAY_URL` to add model wording. Without it the plain text from the test results is shown.

## Technical details

- **Tests:** 17 control tests, each a resource type, a field and an operator, some with a value. High and medium failures block unless waived. A waiver covers one test on one resource.
- **Dates:** waivers and due dates count from a fixed date, 2026-12-08, so a waiver, at most 90 days long, does not lapse while the app runs.
- **Questions:** at most four tests are picked for a question. An accepted question that picks none gets a reply saying to ask a person, and no model call.
- **Model call:** the finding or the question with its test facts, the instructions and the visitor's address are sent to the gateway.
- **Privacy and limits:** there is no sign-in, so anyone can waive a failure and type no name. The audit log is shared by all visitors. It and the runs are held in memory, capped and lost on restart.
- **Not included:** reading real cloud accounts or pipelines, and saving anything to disk.
