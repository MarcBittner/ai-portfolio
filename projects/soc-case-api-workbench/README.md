# SOC Case API Workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://soc-case-api-workbench-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

Security analysts complain about their tools, and a product team has to turn that into a
change that breaks nobody. This workbench follows one request from the customer note, to the
working interface for other programs, to the check of the code behind it.

**Live demo: [soc-case-api-workbench-demo.tanglement.ai](https://soc-case-api-workbench-demo.tanglement.ai)**

The customers, notes, alerts and code changes are all invented.

![Eight customer notes with their labels, and the themes ranked by code](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/soc-case-api-workbench/docs/main.webp)

## Try it

1. On **Read the feedback**, press **Read the notes**. Eight customer notes get a label, and four themes are ranked. Press **Write the feature brief** on the top one.
2. Open **Call the API** and press the six buttons in order. **Ask Harbor Bank for a Lumen Health alert** answers 404. The group close shuts four alerts, and sending it again closes nothing more.
3. Open **Check an API change** and press **Rename Alert.severity to Alert.sev**. It reads "Breaking" and names three clients that would fail. **Add an optional assignee to Alert** reads "Safe".
4. Open **Review a code change** and press **Add an export endpoint**. The merge gate reads "BLOCKED", with the two failed checks and the line that caused one of them.

## Screens

| Screen | What it does |
|---|---|
| Read the feedback | Labels each note by model and by keywords, marks where they differ, ranks the themes |
| Call the API | Sends six real requests to this server and shows each answer |
| Check an API change | Compares four proposed changes with the current interface and lists the clients that break |
| Review a code change | Runs four checks on three sample code changes and shows a review comment |

## How the AI is kept honest

- **Code ranks the themes.** The score is the number of customers times a fixed weight. The model does not see or set it. Its labels do feed the count, so a wrong label can move a theme up or down. The page marks where the model and the keywords differ.
- **Labels come from a fixed list.** A theme or note number the model makes up is dropped, and the keyword label stands in. A label from the list that does not fit the note is kept.
- **The merge gate ignores the model.** Four checks on the added lines decide it. They are text patterns: a line that only mentions the word "tenant" in a remark passes the first check.
- **A comment that approves a failing change is thrown away.** The model's comment must name exactly the failed checks and avoid phrases such as "safe to merge". Praise in other words, such as "ship it", gets through. The gate above it still reads "BLOCKED".
- **Another customer's alert looks as if it does not exist.** The request gets a 404 and no hint. The customer is taken from the `X-Tenant` header, and nothing proves who sent it.

![A blocked code change with the failed checks and the review comment](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/soc-case-api-workbench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> V[Alert and case routes] --> S[(In-memory store per session)]
  A --> F[feedback.py: labels and ranking]
  A --> C[contract.py: compare schemas]
  A --> R[review.py: four checks and gate]
  F --> M[Model gateway, optional]
  R --> M
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn |
| Schemas | Pydantic models, published as OpenAPI |
| Page | One HTML file, no build step |
| Data | Python objects in memory, no database |
| AI | A chat model behind a gateway, called with the standard library |
| Tests | pytest with the FastAPI test client, `ruff` for style |

## Run it

Needs Python 3.11 or newer. It works without a model: keywords and code do the work, and the page says so.

```bash
cd projects/soc-case-api-workbench
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=   # optional: address of a chat gateway
uvicorn socapi.api:app --port 8080
```

Then open http://localhost:8080. The interface is described at `/docs`.

## Technical details

- **Alert list:** pages of up to 100 alerts with a cursor, filtered by status and severity.
- **Safe repeats:** a group close needs an `Idempotency-Key` header. The same key returns the first result, even if the second request names another group.
- **Interface check:** the baseline is read from the running app when it starts. It compares field names, types and whether newly added request fields are required, and nothing about meaning. An existing field turned required is not reported.
- **Feature brief:** the counts, endpoint and criteria come from code. The model adds one sentence, which is dropped if it holds a digit or runs past 40 words.
- **Data:** two customers with ten alerts each. Closed alerts and cases live in memory per browser session, for the 200 most recent sessions.
- **Privacy:** no sign-in. The sample notes and the check results go to the model gateway if one is set.
- **Tests:** they cover customer separation, paging, repeats, ranking, the interface verdicts, the merge gate and rejected comments.
- **Not included:** a database, user accounts, and the search, export and token endpoints that appear in the sample briefs.
