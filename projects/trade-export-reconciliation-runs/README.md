# Trade export reconciliation runs

Two systems should list the same trades. One is your own blotter; the other is a broker's CSV
with different column names, `$1,234.50` prices, sales written as `(300)` and tickers in three
spellings. This app lines them up, reports every disagreement, and keeps a record of each run.

Live: https://trade-export-reconciliation-runs.demo.tanglement.ai (all data is made up)

## Try it (about 3 minutes)

1. **Run the messy export.** A model proposes how the broker's columns map; the table shows what
   code accepted and what share of rows parsed. Then the breaks, and a short run note.
2. **Run after the format changed.** The broker now sends settlement dates and prices in cents.
   The run is blocked and says why; nothing is published.
3. **Show the eval.** Precision and recall per kind of break, against breaks planted on purpose.
4. **Time 50,000 rows** in pandas and in Polars.

You can also paste your own two files at the bottom of the page.

## Why it is built this way

- **The model proposes, code decides.** It can only pick a column name and one of eight named
  cleaning operations. Each choice is checked on every row; a bad one is thrown out and shown.
- **Two engines must agree.** Moving a pipeline from one library to another is safe when both
  run side by side and the results are compared exactly.
- **Blocking beats a wrong report.** A changed unit would otherwise look like hundreds of real
  breaks.
- **A summary cannot invent figures.** A note containing a number the run did not compute is
  discarded.

## Technical details

```
uv venv && uv pip install -e ".[dev]"
.venv/bin/pytest -q && .venv/bin/ruff check src tests
.venv/bin/python -m exportrecon.evaluate          # exit 1 on any regression
.venv/bin/python -m exportrecon blotter.csv broker.csv   # exit 0 clean, 1 breaks, 2 blocked
.venv/bin/uvicorn exportrecon.api:app --port 8080
```

| File | What it holds |
|---|---|
| `ops.py` | the catalogue of cleaning operations |
| `mapping.py` | model prompt, reply parser, name heuristic, per-field validation |
| `engines.py` | the reconciliation in pandas and in Polars |
| `pipeline.py` | gates, run record, run history, benchmark |
| `narrate.py` | run note and its number check |
| `samples.py` | synthetic exports with planted breaks |

- Gates: every field must parse on 98% of rows; 80% of trade ids must appear in both files; no
  field may disagree on more than half of matched trades. Rows that fail to parse under the 2%
  allowance are counted as `dropped_rows` and surface as missing trades.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible gateway. Without it the name heuristic and a
  template note are used, and the page says so.
- Run history lives in memory (last 50 runs), so a restart clears it. Scheduling is left to cron
  or any job runner through the CLI exit codes.
- The eval measures the matcher on generated data. It says nothing about how often a model maps
  an unfamiliar export correctly; that is why every mapping is validated at run time.
- Docker, Python 3.11, dependencies installed with uv.
