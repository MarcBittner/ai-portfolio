# draw-request-work-verifier

A check for construction loan draws. A borrower asks for money against work done, claiming a percent complete on each budget line. The inspector's field report is free text. This tool works out what the report actually supports, holds back what it does not, and writes every release to an audit log. Code decides the money. The model has one small job: turning vague wording ("about half done", "just started") into a number from a fixed list.

**Live:** https://draw-request-work-verifier.demo.tanglement.ai (synthetic data only).

## Try this (about 3 minutes)

1. Open the page. "Clean draw" is loaded. Press **Verify draw**: every claim matches an explicit line in the report, decision APPROVE. Press **Release supported amount**: it is released and appears in the audit log.
2. Pick **Overclaimed draw** and verify. Framing is claimed at 90% but the report says 70%, roofing is claimed with no mention in the report, MEP goes backwards, the inspection is three weeks old and the lien waiver is unsigned. The decision is HOLD and only the supported amount is counted. Press **Release supported amount** with no reason: refused (HTTP 409). Type a reason of 15 or more characters and release: it goes through as an override.
3. Pick **Prose field report** and verify. Fractions ("3 of 4 buildings") and "complete" are read by rules. "About half", "mostly done" and "just started" cannot be turned into a number by rules, so the model picks one value from 0, 10, 25, 50, 75, 90, 100. Each line shows who answered, and the page names the model that did. If no model answers, the line stays unresolved and is held for a person.
4. Change any claimed percent (for example Framing to 99) and verify again. The same code catches it.
5. Open **Eval and gate**, press **Run eval**, then switch off one check (for example OVERCLAIM) and run again: the gate fails and the table shows the defect nothing caught.

## Why it is built this way

A lender pays out real money, so the amounts cannot come from a model. Rules read everything they can. The model is only asked about wording rules cannot number, it can only answer with a value from a short list, and anything else is thrown away. Releasing over a block, or releasing the claimed amount instead of the supported one, needs a written reason and is audited. The eval runs without a model, so a regression shows up without calling one.

## Run locally

```bash
cd projects/draw-request-work-verifier
pip install -e ".[dev]"
(cd web && npm install && npx vite build && cp -r dist ../src/drawverify/static)
uvicorn drawverify.api:app --port 8080     # set LLM_GATEWAY_URL to use a model
pytest -q
python -m drawverify.evals                  # exits 1 below the gate
python -m drawverify.evals --disable=OVERCLAIM
```

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).

## Technical details

- **Stack:** React 18 (Vite) front end, FastAPI back end, one Docker image (node build stage, python 3.11 runtime), stdlib client for the shared LLM gateway.
- **Ledger:** `db.py` uses portable SQL (`BIGINT`, `TEXT`) in an in-memory SQLite database rebuilt on start; the same statements run on Postgres. Money is integer cents; percent of a scheduled amount uses integer division.
- **Reading** (`extract.py`): sentences are matched to budget lines by keyword. Rules: explicit percent (capped at 100), "N of M", "not started", unqualified "complete". Several sentences for one line take the lowest value. A qualifier word (about, mostly, still, nearly...) sends the sentence to the model, called with `max_tokens=6` and temperature 0. The prompt lists a few calibration examples. The answer must be in the fixed list, else the line is `UNRESOLVED`.
- **Decision** (`verify.py`): claimed below already drawn is `REGRESSION`; claimed above the report by more than 5 points is `OVERCLAIM` and is paid at the reported value; no mention is `NO_EVIDENCE` and nothing new is paid; an inspection more than 14 days older than the request or a missing lien waiver is a block. Retainage is 10% of the supported amount. Decisions are APPROVE, PARTIAL or HOLD.
- **API:** `GET /health`, `GET /api/scenarios`, `POST /api/verify`, `POST /api/release` (409 without a reason when blocked or when releasing the claimed amount; a draw releases once), `GET /api/audit`, `POST /api/eval`.
- **Eval** (`evals.py`): 12 labelled sentences in five wording classes (rules must be exact, and must abstain on vague wording), five seeded defects that must each be found, zero false alarms on the clean draw. Gate 100%.
- **Limits:** the data is one invented loan and three scenarios. The small CPU model behind the shared gateway is slow and is labelled when it answers; results are cached by the gateway.
