# HRIS and payroll sync desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://hris-config-sync-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Pay, job titles and new hires reach one employee record from separate systems, and they often
disagree or break. This app syncs them, holds what it cannot trust, and shows where each value
came from.

**Live demo: [hris-config-sync-desk.demo.tanglement.ai](https://hris-config-sync-desk.demo.tanglement.ai)**

All people and vendors are invented.

![The desk after both syncs, with the run log and the held records](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hris-config-sync-desk/docs/main.webp)

## Try it

1. Press the "Run hris sync" button. The run log shows an expired token refreshed and a rate limit waited out. 18 employees are created and 2 are held.
2. Press "Run payroll sync". One page fails twice and is retried. 10 rows are held: 9 use a renamed pay field and 1 is an unknown employee.
3. In the held table, press **Ask the model** on the payroll row for E-1012. Check the dry run. If the renamed field was picked, press **Apply the fix** and run payroll again: 7 people update, 10 are unchanged and 3 stay held.
4. Click the employee E-1012. The trace lists each run, the mapped fields, their raw vendor values and the result.
5. Press **Draft a connector config** for the new-hire sample, then **Add and run this connector**. With a correct mapping, three new hires are created.

## What it does

| Part | What it does |
|---|---|
| Connectors | One config per source: auth, retries, owned fields and field mapping |
| Run log | Requests, retries and waits for the last 10 runs. Waits are recorded, not slept |
| Held records | Rows that were not written, with the reason |
| Employees | The merged record, and a trace when you click a row |
| New vendor: draft a connector config | Sample records in, a checked mapping out |
| Integration health | Runs, requests, errors, retries, error rate, written and held counts |

## How the AI is kept honest

- **Drafted mappings are run on the sample records.** A mapping that fails its check is left out of the connector. The check does not test meaning: a title read from the department field passes.
- **A renamed field must be one that is really there.** The model's pick counts only if the held row has that field and the config did not map it when the row was held. Otherwise a name match in code may pick one. The explanation sentence beside it is not checked.
- **A fix is dry-run before it is applied.** The server rejects a fix whose dry run frees no held record or changes good mapped values. It does not check settings: a direct API call can change the owned fields or the vendor.
- **A run writes only the fields the connector owns, plus a new record's id.** Payroll owns salary and pay frequency and cannot create people. The limit is the config itself: a changed config sent straight to the API can add owned fields.

![A held payroll row with the proposed config change and its dry run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/hris-config-sync-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  V[Stand-in vendor APIs] --> E[Sync engine]
  A --> E --> S[(In-memory workspace)]
  A --> G[Explain and draft] -->|optional| M[Model gateway]
  G --> C[Code checks]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Page | One HTML file with inline script |
| Storage | in memory only |
| AI | An external model gateway, with a scripted fallback |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from the project folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src uvicorn hrissync.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to use a model. Without it, the scripted fallback answers.

## Technical details

- **Model use:** with **use the model** unticked, scripted name and value matching answers and says so.
- **What leaves the server:** with a gateway set, held-row error messages, unmapped values or pasted sample values are sent to it, with a visitor id read from the request.
- **State:** one workspace per page load, held in memory. The 200 most recently used are kept. A restart clears them.
- **Transforms:** `copy`, `trim`, `lower`, `upper`, `date:<strptime format>`, `dollars_to_cents`, `enum`, `name_first` and `name_last`. A built-in config or an applied fix may list several source paths, and the first one present wins.
- **Data:** fixed lists in `src/hrissync/vendors.py`, with faults placed on purpose.
- **Not included:** real vendor connections, a real token endpoint, scheduling and sign-in. Only a connector named `ats` whose fields pass on the new-hire sample can be added. Drafting accepts at most 20 sample objects and 20,000 characters.
