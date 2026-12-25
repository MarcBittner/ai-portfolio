# Claims

"API probe" means: uvicorn on port 8700 with a scratch LAKE_DIR, requests sent with httpx.
"Live walk" means: headless Chromium against the live address, 2026-12-25.

## Bold claims

- "Four checks decide the banner." | src/lakeclose/pipeline.py:182 | Live walk: banner held with 3 failing, then 2, then ready once all four read PASS.
- "They ask that something was loaded, no rejected row is waiting, ERP and warehouse item codes map to products and invoiced cases equal shipped cases." | src/lakeclose/pipeline.py:171 | API probe: each of the four turned from false to true along the path.
- "Limit: the first check does not confirm that each of the sources arrived, and there is no publish button." | src/lakeclose/pipeline.py:171 | API probe: after a reset, Tuesday alone (no sales rows) passed the first check. Read static/index.html: the buttons are two loads, Replay, Reset and Save mapping.
- "Replaying a file does not undo a correction." | src/lakeclose/pipeline.py:65 | API probe: monday, map, tuesday, then tuesday and monday again: 0 inserted and updated, order lines unchanged. Also tuesday first, then monday, then map: same order lines.
- "A stored silver row is updated only when the incoming one has a newer `updated_at`." | src/lakeclose/pipeline.py:65 | Same probe.
- "Limit: a row that passes the checks and has a later timestamp overwrites the stored one." | src/lakeclose/pipeline.py:65 | Merged a silver.erp row with a later updated_at and other case count: it replaced the stored one.
- "A count typed as text is set aside, not guessed." | src/lakeclose/rules.py:18 | API probe: the "3O" row was in quarantine with its reason and was not in silver.wms (9 of 10 rows).
- "The row goes to quarantine." | src/lakeclose/rules.py:18 | API probe: after Monday the "3O" row was listed in quarantine with its reason.
- "Limit: the row checks cover key fields and counts, not every column." | src/lakeclose/rules.py:13 | Read reject_reason.
- "A new warehouse code waits for a person." | src/lakeclose/pipeline.py:100 | API probe: WH-GNL-12B stayed unmapped until /api/map. Lower-case code and lower-case SKU got 422.
- "Limit: the app refuses a second mapping of the same code; **Reset** clears it, along with the loaded data." | src/lakeclose/pipeline.py:100 | API probe: a second mapping of the same code got 422; after a reset the code was unmapped again.
- "Until mapped, the code can count on both sides of the dispute figure." | src/lakeclose/pipeline.py:163 | API probe after Monday: SO-502 Ginger Lime invoiced not shipped $540 and unmapped WH-GNL-12B $540.
- "Store history is dated." | src/lakeclose/sql/dim_store.sql:2 | Live walk: S04 had Central to 2026-03-09 and East from then.
- "One store moves from Central to East, and its order from before the move keeps Central." | src/lakeclose/sql/order_recon.sql:27 | API probe: SO-504 region Central after Tuesday.

## Numbers and other sentences

- "The week is held with three checks failing and $3,048 in dispute." | src/lakeclose/static/index.html:69 | Live walk step 1 showed exactly this.
- "The dispute drops to $1,968." | src/lakeclose/pipeline.py:161 | Live walk step 2.
- "The page reports that the replay changed 0 silver rows." | src/lakeclose/static/index.html:97 | Live walk step 4: "Replay of the tuesday files changed 0 silver row(s)."
- "Four checks, each marked PASS or HOLD" | src/lakeclose/static/index.html:22 | Live walk, and read the style rules.
- "the app caps the load count at 20." | src/lakeclose/api.py:45 | API probe: the 21st load got 409.
- "Do not point `LAKE_DIR` at a folder with other files in it, because they can be lost." | src/lakeclose/pipeline.py:46 | Started the app with a file in LAKE_DIR: the file was gone.
- "Anyone who can reach the app can load, map and reset." | src/lakeclose/api.py:31 | Read api.py: no authentication. The probes sent no credentials.
- "A separate test compares the Spark gold tables with the app's after loading both batches." | tests/test_spark_parity.py:19 | pip install -e '.[dev,spark]' in a scratch venv, pytest tests/test_spark_parity.py: 1 passed. It does not map the new code.

## Not run

- git clone: used a copy of the checkout. The other Run it commands ran in that copy (6 passed, 1 skipped), with port 8701 in place of 8000.
- docker build: no Docker daemon here. The README prints no Docker command.

## Pictures

Pending. docs/main.webp and docs/after.webp are linked and were not made.

## Unsure

- The alt text of the two pictures is general, since the pictures do not exist yet.
