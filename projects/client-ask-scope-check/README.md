# Is the client's new request already in the contract?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://client-ask-scope-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A client asks for one more thing. The person running the project has to say whether the signed
statement of work covers it, and if it does not, offer a way to add it.

**Live demo: [client-ask-scope-check.demo.tanglement.ai](https://client-ask-scope-check.demo.tanglement.ai)**

The client, contract, mails, hours and prices are made up.

![A request that is not in the contract, the deciding sentence and the two ways to add it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/client-ask-scope-check/docs/main.jpg)

## Try it

1. Pick one of the four mails and press **Check it against the contract**.
2. Read the verdict and the sentence marked in the contract.
3. Move the hours, or take something else out: price, go-live date and draft reply follow.

## How it works

| Step | Done by |
|---|---|
| In, not in or partly, and the deciding sentence | a Claude model; 5 answers per mail, recorded when the page was built |
| Is that sentence in the contract, word for word? An answer without one is refused | code |
| Price, new date, what can be taken out instead | arithmetic on a made-up rate card |
| Sending the reply | the person, from their own mail |

The page shows the answer most of the five runs gave and says how many agreed.

Limits: four fixed mails and one contract. The check proves that a quoted sentence exists, not that it is
the right one; a person reads it before answering.

The method is change control against the signed scope, as in Virginia's state
[project management guideline](https://www.vita.virginia.gov/media/vitavirginiagov/it-governance/psgs/pdf/COV-ITRM-Project-Management-Guideline-CPM-110-05.pdf).

## Run it

```
pip install -e '.[dev]'
pytest
uvicorn scopecheck.api:app --app-dir src --port 8080
```

`python3 scripts/record.py` records the model answers again. It needs the Claude command line.
