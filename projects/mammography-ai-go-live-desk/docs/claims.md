# Claims checked against the code

- "A site shows "Go" when each of its checks passes; there is no field to type it in." | src/golive/readiness.py:55 | fixed both Lakeside rows on the live page and it turned Go
- "Views, image type and transfer syntax are read from DICOM header objects, and the order match from an HL7 message." | src/golive/readiness.py:31 | code read; tests/test_api.py
- "These objects are built by the app, with no pixel data, and the certificate check is a simulated flag." | src/golive/readiness.py:43 | code read
- "A failure that matches no rule is not reported." | src/golive/logs.py:21 | logs.diagnose("all quiet") returns nothing
- "With items open, a draft is replaced by the standard template if it leaves out a title or contains a listed phrase such as "is ready" as written." | src/golive/ai.py:13 | stub drafts in tests/test_api.py
- "Other wordings can get through." | src/golive/ai.py:18 | stub "Item A is done, the site can go live. Please confirm." was kept
- "A pasted log is not sent." | src/golive/api.py:100 | code read: diagnose runs rules only

## Numbers
- "The top line shows 8 implementations in progress, 6 blocked, 2 cleared and 1 engineer over capacity." | src/golive/static/app.js:21 | live page after Reset sample data
- "**Uplink need:** studies per day at 160 MB each, over 8 open hours, times a peak factor of 3." | src/golive/readiness.py:17 | code read; Harbor shows 35 Mbps
- "**Data:** nine invented sites and five engineers." | src/golive/data.py:15 | code read

## Not run
- `pip install -e '.[dev]'` was not run as written; packages were installed with uv into a venv, then `pytest -q` (10 passed).
- A model endpoint was not configured locally. On the live page the model draft was rejected and the template shown.

## Pictures
pending

## Unsure
none
