# psirt-advisory-desk

![PSIRT desk](docs/screenshot.png)

An outside researcher reports a bug in a streaming data platform. This page does the product security response: scores it, names the team that fixes it, proposes a fix for the whole class of bug, and drafts the advisory, which cannot publish until there is a released fix and a test that keeps it fixed.

**Live:** https://psirt-advisory-desk.demo.tanglement.ai · all reports are synthetic; publishing is simulated.

## Try it (about three minutes)

1. **VR-101, an overflow in the C++ wire parser.** CVSS 9.8, owned by the engine team, each score choice backed by a quoted sentence from the report, plus a libFuzzer harness skeleton.
2. **Draft with model.** The model writes only the customer-facing Impact paragraph. It is thrown out if it adds a number, an identifier, exploit detail or a claim nobody checked.
3. **Check publish gate.** Blocked. Add a fix version such as `24.2.7`, tick the two boxes, check again.
4. **VR-107 and VR-108.** A second report of the same bug is linked, not published twice. A demand for payment with no details is sent back.
5. **Paste your own report** and see how it is triaged.

## Why it is built this way

- **Code decides, the model writes.** Class, score, owner, deadlines, duplicates and the publish gate are plain tested code. With no model the page still works.
- **Evidence beside every score.** A reviewer can disagree with a sentence instead of a number.
- **Fix the class.** Each bug class maps to one shared fix and one CI check, so the same mistake cannot merge again.

What it does not do: read a real mailbox, request CVE ids, or run the fuzzer. The rules are keyword patterns written alongside eight sample reports.

## Technical details

- Python 3.11, FastAPI, one static page, no database.
- `engine.py`: CVSS 3.1 base score per the specification (tested against published vector values); fix deadlines Critical 7, High 30, Medium 90, Low 180 days; 90-day disclosure clock; duplicate = same class and component as an earlier triaged report.
- Model calls go through a shared gateway (`LLM_GATEWAY_URL`); the answering tier is shown. `check_impact` is the output filter.
- Run: `pip install -e ".[dev]" && uvicorn psirt.api:app --app-dir src --port 8080`; tests: `pytest -q && ruff check src tests`.
