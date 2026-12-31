# Can an AI answer be traced to the record it came from?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://source-traced-record-search.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

A language model that answers from a patient record is only as good as what it is given. This desk
takes lab, visit, note, claim and campaign feeds, holds the bad records, splits and indexes the rest,
searches only what the asking role may see, and shows the path from each answer back to its source.

**Live demo: [source-traced-record-search.demo.tanglement.ai](https://source-traced-record-search.demo.tanglement.ai)**

All patients, records and campaigns are made up.

## What you can do

- Load the feeds and see which records are held and why; untick a check to let them in.
- Ask as a clinician, billing or marketing, and open the source message behind the answer.
- Run 13 labelled questions as a release gate, and compare three ways of splitting records.
- Send your own HL7 v2 lab result through the checks.
- Export the chunks as JSONL with dataset version, source system, record and date.

## Technical details

Python 3.11, FastAPI, SQLite. Each request builds an in-memory database: `record` (with the reason it was
held) and `chunk` (text and vector). Role and patient are SQL filters applied before ranking. Ranking mixes
query word coverage, BM25 and cosine similarity of hashed character trigrams. These are small hashed
vectors, not a model's embeddings, and no language model is called: the answer is the quoted top chunk.
The dataset version is a hash of the settings and chunk texts.

The notes are C-CDA-style XML, not full C-CDA documents, and the claims are a few X12 837 segments, not a
full transaction. The role selector stands in for sign-in.

On AWS the same stages would be S3 and Glue for the feeds, a warehouse for `record`, a vector index for
`chunk` and Bedrock for worded answers; none of that is in this demo.

```bash
pip install -e '.[dev]'
pytest && ruff check .
uvicorn tracedrag.api:app --port 8080
```
