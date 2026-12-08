# self-healing-scraper-agent

![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg) ![FastAPI](https://img.shields.io/badge/FastAPI-API%20%2B%20SPA-009688.svg) ![Tests](https://img.shields.io/badge/tests-pytest-brightgreen.svg)

**Live:** https://self-healing-scraper-agent.demo.tanglement.ai

A scraping agent for finance pages that looks after its own extractors. Give it a page and a schema and it writes an extractor, checks the output against the schema and against last week's data, and, when the page changes under it, works out what broke and repairs the extractor. Every repair is shown as a diff and logged. It only ever fetches the three pages bundled in the app (fund holdings, a regulatory filings feed, an earnings calendar), all with invented issuers and figures.

![Agent steps, repair diff and extracted data](docs/screenshot.png)

## Try it (about three minutes)

1. Open the live link and press **1. First run**. The filings page turns away plain clients with a "verify you are human" page. The agent notices, switches to a browser-like client, perceives the page, asks the model to write an extractor, and validates the result. The step list says which model answered; if the answer is unusable or came from the offline tier, the agent says so and a deterministic writer takes over.
2. Press **2. Numbers silently change format**. The selectors still work, so nothing looks broken, but prices and share counts now use European separators and the dates run day-first. The agent catches it because the values are orders of magnitude off the last good run, and repairs only the number and date formats.
3. Press **3. The site is redesigned**. Every CSS class on the page is renamed. The cached extractor matches nothing, validation fails, and the agent rewrites it. The repair appears as a diff, and the run ends with the same eight rows as before.
4. Press **4. Run it again**. The redesigned page has not changed again, so the agent replays its cached extractor: fewer steps, no model call.
5. While a run is going press **Take over**. The agent stops until you press **Step** or **Resume**. You can also edit the extractor JSON and press **Apply my edit and run again**; your edit is validated like any other.
6. Open **Memory and repair log** for the cache and every repair, and **Eval** for the table across all 3 pages x 4 layouts.

## Why it is built this way

- **Code decides, the model proposes.** A model may write or rewrite an extractor, but its proposal is used only if it passes the same checks as everything else. Otherwise a deterministic writer, which reads the page structure, takes over, and the page says why.
- **Detection beats repair.** The expensive failure in production data pipelines is the page that still parses but returns wrong numbers. Each run is validated for schema, row count and value drift against the last good run, so a silent format change is caught as surely as a missing table.
- **Heal the smallest thing.** If selectors match but values drift, only the number formats change. If the layout changed, the extractor is rewritten. A repair that does not validate is never saved, and the run hands over to a person.
- **Remember what worked.** The extractor and the client profile that got past the challenge page are cached, so the second run is cheaper and faster.
- **Labelled honestly.** The target pages are bundled and the challenge page is a stand-in for a real bot wall; the agent does not browse anything else, and no real site or proxy is touched. Rendering uses plain HTTP and an HTML parser, not a headless browser. The small model on the free gateway is slow and often wrong, which is exactly why its output is validated.

## Run it locally

```bash
cd projects/self-healing-scraper-agent
pip install -e ".[dev]"
PYTHONPATH=src uvicorn scraper_agent.api:app --port 8080   # http://127.0.0.1:8080
PYTHONPATH=src python -m scraper_agent.eval                # offline eval, exit 1 on a regression
pytest -q
```

Set `LLM_GATEWAY_URL` to let the agent ask a model for extractors; without it the deterministic writer is used.

## Technical details

- **Stack:** Python 3.11, FastAPI, BeautifulSoup with CSS selectors, one static page. State is in memory per browser session (up to 300 kept); nothing is written to disk. Container: non-root, read-only root, 256 MB.
- **Target** (`target.py`): three goals, four layouts each (`base`, `renamed`, `restructured` table-to-cards, `locale` with `1.204,50 CHF`-style numbers and `dd.mm.yyyy` dates). The filings page serves a challenge body to any user agent without "Mozilla".
- **Extractor** (`extract.py`): a JSON spec of a row selector, a selector per field and a number/date format per field. Values are parsed strictly by kind (`us` and `eu` number grammars are disjoint enough that a wrong format fails to parse or drifts). Validation: row selector matches, every field readable, row count within 25% of history, and for integer and money fields at most a quarter of values more than 3x off history by ticker.
- **Writer:** the induction step groups repeating sibling elements, maps schema fields to cells by header, `data-label` or `aria-label`, then by value type, picks a stable selector per cell (data attribute, unique class, or `nth-of-type`) and a row selector anchored to the nearest classed ancestor, then chooses each field's format by testing candidates against history.
- **Agent** (`agent.py`): a generator of steps: plan, fetch (with client-profile escalation), perceive, cache lookup or write, validate, diagnose (selectors broken vs formats drifted), repair, re-validate, save. Model calls go to `LLM_GATEWAY_URL` (`llm.py`), identical prompts hit the gateway cache, and the reply's tier and model label are shown on the step.
- **API** (`api.py`): `POST /api/runs` creates a run, `POST /api/runs/{id}/step` advances one step. `pause`, `resume` and `override` implement takeover; a paused run only advances with `?force=true`. The fetch goes over real HTTP to the app's own `/target/...` route.
- **Eval** (`eval.py`): per goal, learn on `base`, then for each layout check that the stale extractor is flagged, and that a healed run reproduces the ground truth exactly; also that a second run takes fewer steps. Gate: 100% detection, 0 false alarms, 100% exact, cached faster. Runs on the deterministic writer only, so it reproduces to the digit.
- **Tests (`pytest -q`):** strict parsing, induction on all 12 pages, challenge escalation and profile caching, heal and diff for each layout change, silent drift caught only by history, model proposals accepted only when valid (valid, wrong selector, offline tier, gateway error), no model call on cache hit, takeover semantics, human edits, session reset, eval gate.
- **Deploy contract:** `GET /health`, `$PORT`, `oracle.conf` (256 MB, 0.5 CPU).
