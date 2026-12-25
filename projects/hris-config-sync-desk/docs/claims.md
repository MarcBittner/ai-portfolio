# Claims, for the reviewer

- "The server rejects a fix whose dry run frees no held record or changes good mapped values." | src/hrissync/api.py:125 | POST /api/apply-fix with the unchanged payroll config answered 409 (tests/test_api.py)
- "It does not check settings: a direct API call can change the owned fields or the vendor." | src/hrissync/engine.py:129 | POST /api/apply-fix with title added to owns and the two pay paths answered 200
- "10 rows are held: 9 use a renamed pay field and 1 is an unknown employee." | src/hrissync/vendors.py:128 | live app, Run payroll sync: held 10; table listed base_pay missing rows
- "7 people update, 10 are unchanged and 3 stay held." | tests/test_core.py:74 | live app, apply the fix then Run payroll sync: updated 7, unchanged 10, held 3

## Not run

None of the Try it steps. All five were done on the live address with a browser.
`pip install -e '.[dev]'`, `pytest -q` (20 passed) and `uvicorn` were run on a copy of the folder with Python 3.13; `/health` answered.
The check ran with --no-net: github.com pages answer 403 from this session.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing kept that was not tried.
