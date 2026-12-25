# Claims

Local runs: `pip install -e '.[dev]'`, `pytest` (9 passed), `python -m exportrecon.evaluate` (PASS), page on `uvicorn exportrecon.api:app` walked with headless Chromium, 2026-12-24. No model gateway was set.

- "The model proposes, code checks." | src/exportrecon/mapping.py:104 | pytest test_bad_model_fields_are_rejected_and_replaced; read propose()
- "For each field it names a column and one of eight cleaning steps." | src/exportrecon/ops.py:51 | read OPS and ALLOWED
- "The step must read 98% of rows." | src/exportrecon/mapping.py:10 | read MIN_PARSE_RATE and validate()
- "A field that fails falls back to a guess from the column name, if one matches." | src/exportrecon/mapping.py:10 | read validate() and propose()
- "A wrong column that reads cleanly can still pass." | src/exportrecon/mapping.py:39 | read validate(): only parse rate, column and op are checked
- "Two engines are compared." | src/exportrecon/pipeline.py:92 | live page: "returned identical breaks"
- "The breaks are worked out in pandas and in Polars." | src/exportrecon/engines.py:23 | read engines.py
- "If the two lists differ, the run is marked blocked." | src/exportrecon/pipeline.py:92 | read pipeline.run; not forced
- "Both engines read the same cleaned rows, so a cleaning mistake passes both." | src/exportrecon/engines.py:14 | read clean()
- "Doubtful runs are blocked." | src/exportrecon/pipeline.py:99 | page: changed export marked blocked
- "The page then lists no single trades, though the API reply can still carry them." | src/exportrecon/static/index.html:77 | read render(); read pipeline.run

- "Reading values: numbers such as $1,234.50 and (300) are read, and the sign is dropped." | src/exportrecon/ops.py:13 | read _number(); samples use both forms and every row parsed

## Not run

- A model reply: no gateway was set.
- Run with `--port 8080`: run on port 8129 instead.

## Pictures

Pending. No live address: both demo hosts answered 404 on 2026-12-24.

## Unsure

None.
