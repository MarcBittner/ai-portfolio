# Object edit key rescue

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://object-edit-key-rescue-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PySpark](https://img.shields.io/badge/PySpark-E25A1C?logo=apachespark&logoColor=white)](https://spark.apache.org/)

Planners edit order lines in an app that sits on nightly data. The data platform stores each edit under the line's key. When a pipeline change hands out other keys, the edits land on other lines or vanish. This app shows which ones before the merge, finds a key that holds, and writes the files that move the edits.

**Live demo: [object-edit-key-rescue-demo.tanglement.dev](https://object-edit-key-rescue-demo.tanglement.dev)**

The buying desk, its orders and its edits are invented.

![A branch that must not be merged, with the edits that would land on the wrong order line](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/object-edit-key-rescue/docs/screenshot.png)

## Try it

1. Read the red verdict. With a row number as key, 29 of 30 edits would show on the wrong object after the merge, and 22 already do.
2. Under **Try a key of your own**, tick `po_number` and `po_line` and press **Try this key**. It fails, because the branch brings a second company with the same order numbers. Press the button **Use** company + po_number + po_line.
3. In step 3, for `promised_date`, compare the three choices. Take **The newer one wins, by this column's own change time**. For `priority`, take **The edit wins**.
4. Press the button that adds the 2 **edits made since** the export. One replaces an older note.
5. Press **Download transform.py** and **Download edits_to_apply.csv**. **What stays behind** names each edit that is not applied again, with the reason.

## What it does

| Part | What it does |
|---|---|
| Where each edit lands | The object an edit was made on, where the live app shows it, and where the merge puts it |
| A key that names the same object in each build | Tests sets of up to three columns over the builds, and explains why others fail |
| Who wins when the source has a value too | Three choices for each property, with the edits each one would cost |
| Move the edits | The order of steps, a PySpark transform and the list of edits to apply |
| Your own files | Paste, edit or choose your own builds and edits |

## Why it is built this way

- **An edit is read against the build of its day.** With an unstable key, the same key meant another line on Monday. The app looks the key up in the build that was live when the edit was made. The limit: it needs that build in the file, and says so when it is missing.
- **The key is chosen by what it finds again.** A row number is unique and never blank, yet it points to another line tomorrow. So the app compares the content behind each key from one build to the next. The limit: it knows these builds only, and a later source can still collide.
- **A row's change time is a trap.** If the newer value wins by the time of the whole row, a new quantity removes a planner's date. The app counts those edits and writes a change time for the single column. The limit: that time is as fine as the builds are.
- **The transform gives the same keys as the app.** `tests/spark_parity.py` runs the generated code in a local Spark and compares keys and change times. The limit: the platform's own module is replaced by a stand-in, so it has not run on the platform.

![The new key holds, and each edit is applied again or has a reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/object-edit-key-rescue/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[FastAPI]
  A --> T[tables.py: builds and edits]
  T --> K[keys.py: which columns name an object]
  K --> P[plan.py: where each edit belongs]
  P --> F[files.py: PySpark transform and edit list]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 19, TypeScript, Vite |
| API and rules | Python 3.11, FastAPI, Pydantic |
| Generated code | PySpark, with a primary key check that fails the build |
| Tests | pytest, Vitest, ruff, and a separate check in a local Spark |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/object-edit-key-rescue
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn editrescue.main:app --port 8080
```

Then open http://localhost:8080. The Spark check needs Java and `pyspark`.

## Technical details

- **Privacy:** the server has no database and writes no file. A reload starts again with the sample.
- **Second sample:** **Hash with a date in it** holds the same work under another bad key. There the edits vanish on the lines whose date moved. A test checks that both samples give the same list of rescued edits.
- **Keys:** spaces, letter case and leading zeros are ignored, so `00010` and `10` are one line.
- **Input:** up to 3000 rows, 20 columns and 2000 edits. Edits of single values only: no created or deleted objects, no links.
- **Edit times:** edits that are applied again carry the time of the move on the platform. The original time and person stay in the file.
- **Not included:** a connection to a platform, applying the edits, sign-in, and a check of access rights. No model is used.
