# May this downloaded AI model run on our servers?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://downloaded-model-run-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![safetensors](https://img.shields.io/badge/safetensors-4B5563)](https://huggingface.co/docs/safetensors)
[![picklescan](https://img.shields.io/badge/picklescan-4B5563)](https://pypi.org/project/picklescan/)

Teams download AI models from the internet, and some model files can run a program on the computer
that opens them. This page checks a file before it gets that far. It answers allowed or refused,
gives the exact reason and keeps a line for the records.

**Live demo: [downloaded-model-run-check-demo.tanglement.dev](https://downloaded-model-run-check-demo.tanglement.dev)**

The company, its rule and the model files are made up.

![A refused model file with the instructions found inside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/downloaded-model-run-check/docs/screenshot.png)

## Try it

1. Under **Downloaded model file**, keep `ticket-router.safetensors` and press **Check this file**. It reads ALLOWED.
2. Pick `spam-filter.pkl` and press **Check this file**. It reads REFUSED and lists the instructions that would run a program. **Convert to safetensors and check again** is greyed out, with the reason.
3. Pick `doc-tagger.pkl` and check it. Only its old format fails. Press **Convert to safetensors and check again**. The copy reads ALLOWED.
4. Pick `image-sorter.safetensors` and check it. Its licence is not allowed. Press **Allow cc-by-nc-4.0 and check again**. It passes, and **The record** shows the rule change.
5. Pick `reply-ranker.safetensors` and check it. Its content does not match the published fingerprint. Press **Reset sample data** to start over.

**Show me around (4 steps)** walks through steps 2 and 3.

## What it does

| Part | What it does |
|---|---|
| Downloaded model file | Five made-up files, plus any copy you converted. Visitors cannot upload |
| Four checks | Contents, fingerprint (SHA-256), file format and licence |
| Instructions found | For a pickle with a function that is not allowed, shows the file's own instructions as text |
| Convert | Makes a safetensors copy of a plain pickle, then checks the copy |
| Allow a licence | Adds the licence to your rule, then checks again |
| The record | One line per check, conversion and rule change, with time, file and fingerprint |

## Why it is built this way

- **A suspicious file is read, never opened.** Python's `pickletools` and `picklescan` list its instructions without running them. A test watches Python's `pickle.find_class` event while the page acts on the bad file, and none fires.
- **A matching fingerprint is not enough.** `spam-filter.pkl` is exactly what its sender published, and is still refused for what is inside.
- **Conversion accepts a short list.** Three `numpy` names, which plain blocks of numbers need. The list is checked on the scan and again during the load. The limit: many honest model files would be refused.
- **A converted copy stays tied to its source.** The record holds both fingerprints, because no publisher ever released the copy.

![A converted copy that passes, with the record below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/downloaded-model-run-check/docs/detail.png)

## Who runs it this way

Addresses opened on 31 December 2026.

- Hugging Face, a large public model library, describes scanning every uploaded file and listing what each pickle would import, without running it: [Pickle Scanning](https://huggingface.co/docs/hub/security-pickle).
- The same library names `picklescan` as a tool it developed: [third-party scanning](https://huggingface.co/docs/hub/security-protectai).
- It recommends converting pickle weights to safetensors: [Convert weights](https://huggingface.co/docs/safetensors/convert-weights).
- The Python manual shows how to limit what a load may fetch: [Restricting Globals](https://docs.python.org/3/library/pickle.html#restricting-globals).
- Licence names come from its [licence list](https://huggingface.co/docs/hub/repositories-licenses).

## Architecture

```mermaid
flowchart LR
  B[One static page] --> A[FastAPI: app.py]
  A --> C[check.py: four checks]
  C --> S[safetensors]
  C --> P[pickletools and picklescan]
  A --> V[convert.py: allowed list]
  V --> S
  A --> M[(Rule, copies and record in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript, no build step |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Model files | safetensors, picklescan, NumPy |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11.

```bash
cd projects/downloaded-model-run-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
uvicorn modelcheck.app:app --app-dir src --port 8080
```

Then open http://localhost:8080. `python tools/make_samples.py` writes the sample files again.

## Technical details

- **Privacy:** the page asks for no personal data. A cookie with a random value keeps each visit apart. The server log holds caller addresses.
- **Limits:** memory holds 500 visits and 40 record lines each. A restart clears them. The record can be lost and is not tamper-proof.
- **Data:** the files hold random numbers, not trained models. The hidden program would only print one line.
- **Tests:** each check, conversion and refusal, separate visitors, the reset, and that the only unpickler is the restricted one.
- **Assumptions:** the publisher's fingerprint and licence arrive by a trusted route. The page does not check who wrote them.
- **Left out:** a cluster, a model registry, signing, approvers and a language model. Fixed checks answer.
- **Not handled:** zipped PyTorch files and other formats are refused as unknown.
- **Extra sample:** a fifth, plain pickle was added so that conversion has a file it may accept.
- **Main choice:** an allowed list, not a list of known bad names. A bad list misses the next trick.
- **At ten times the size:** keep the record in a database and scan large files in separate isolated workers.
- **People's data:** none is collected. A real record would name approvers and need a retention rule.
