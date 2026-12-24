# Allergy Lab Results Pipeline

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An allergy clinic gets blood test results from labs in two formats. Each has to reach the right
patient's chart once. This app files them, holds the ones that fail its checks and says why,
and answers questions by quoting the record.

This demo has no live address now. Run it with the commands below.

All patients and results are invented.

![Incoming lab messages, two of them held, above a patient chart](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/allergy-lab-results-pipeline/docs/main.webp)

## Try it

1. Press **Receive today's lab messages**. Six new messages arrive under two older ones: three are stored, one resend is marked duplicate, and two are held as dead-letter.
2. Read the held rows. One uses a lab code the clinic has not confirmed. The other has a date of birth that does not match the chart.
3. Press the "Confirm f256 = Walnut and replay" button. That message is filed and Walnut appears in Ava Reyes's chart. The birth date mismatch stays held.
4. Under **Ask this chart**, keep the question about peanut and press **Ask**. A clinic note and a lab result appear, each with its source.
5. Ask about "penicillin history?". No matching text is found, so no answer is given. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Incoming messages | Each message's outcome and reason, with format and record when the message parses |
| Patient chart | Latest results with class, previous value and a review mark. Results on one date replace each other |
| Ask this chart | Up to four matching latest results and clinic notes for one patient |
| Clinic summary | SQL over the latest results for each patient and allergen |

## Why it is built this way

- **The queue carries only a storage key.** The raw message is saved to one bucket with server-side encryption, and the queue message points to it.
- **A filed message is not filed twice.** A conditional write on the message id marks a later copy duplicate. It also catches a different message that reuses a filed id and passes the other checks.
- **A birth date mismatch is held.** It is not filed, and confirming a test code does not release it. The check uses record number and birth date; the name is not compared.
- **Answers come from the record.** Clinic notes are quoted and lab lines are written from stored values. Text is found by shared words, so it may not answer the question.

![The held birth date mismatch after the walnut code is confirmed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/allergy-lab-results-pipeline/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI]
  A --> I[ingest handler] --> S[(S3 raw message)]
  I --> Q[SQS queue] --> W[worker handler]
  W --> D[(DynamoDB chart)]
  W -->|refused| X[Dead-letter queue]
```

In the demo these services are emulated in the app's own process by moto.

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, Uvicorn |
| Cloud code | Lambda style handlers with boto3; an AWS SAM template |
| Data | DynamoDB, S3 and SQS, emulated by moto; SQLite for the summary |
| Search | BM25 ranking written in the project |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/allergy-lab-results-pipeline
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn allergy_pipeline.api:app     # http://127.0.0.1:8000
```

## Technical details

- **Formats:** HL7 v2 ORU^R01 and FHIR R4 bundles. This is a reader, not a full validator.
- **Limits:** a message is at most 64000 bytes. Classes use fixed IgE bands, and class 3 or higher is marked for review. A value sent as below a limit is read as the limit itself.
- **Data:** resets on restart, with the reset button and with each new batch, and is shared by all visitors. No real AWS account is touched.
- **Model:** none is called.
- **Known fault:** a bundle with an empty birth date field returns a server error instead of being held.
- **Tests:** parsing, class edges, duplicates, hold and replay, quoted and refused answers, and that the template matches the code.
- **Not included:** sign-in, a deployment of the template and any clinical advice.
