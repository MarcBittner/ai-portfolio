# marketing-review-client-gate

An AI that reviews fund marketing is read by compliance officers, and each client has its own rules. A prompt change
that helps on average can quietly stop catching something one client depends on. This app runs every proposed
prompt or model change against a labelled set **per client** and blocks the release if any one of them gets worse.

**Live:** https://marketing-review-client-gate.demo.tanglement.ai (all firms and documents are fictional).

![The gate blocking a change that improves the average](docs/screenshot.png)

## Try it (about three minutes)

1. **The page opens on a blocked release.** "Quieter prompt" removes false alarms, so the average improves. One
   institutional client now misses gross returns shown without net returns, so it is blocked.
2. **Open the missed case.** Click *Open C1*. The proposed prompt flags nothing; production flags the missing net figure.
3. **Narrower fix.** Same noise reduction without the shortcut. Every client passes: ship.
4. **Cheaper provider.** Identical quality at a third of the cost, blocked because one client's data-handling rules do
   not allow that provider.
5. **Ask the live model** to review any piece, including your own text. A finding is kept only if its rule applies to
   the client and its quoted words are really in the document.

## Why it is built this way

- **Scored per client, not on average.** An average hides the one account that regressed.
- **Code decides ship or block.** The rules of the gate are a few lines anyone can read and audit.
- **Data-handling rules are part of the gate.** A model or provider swap is a release like any other.
- **The model has to show its evidence.** An answer that quotes words not in the document is thrown away.

## Technical details

Python, FastAPI, one static page. No database: the labelled set is in `src/reviewgate/data.py`.

| File | What it does |
|---|---|
| `data.py` | Review rules, three fictional clients with their allowed providers, 22 labelled pieces |
| `review.py` | The prompt versions under test, as repeatable rule-based stand-ins |
| `gate.py` | Precision and recall per client; new misses, extra false alarms or a disallowed provider block |
| `llm.py` | Live review through the shared model gateway, with quote and rule validation |

The gate does not call a model: each prompt version is a deterministic stand-in so a run is instant and repeatable,
and the cost figures are illustrative. In a real system the same gate would score recorded model outputs for each
version. The live review uses a small CPU-hosted model with a few worked examples. It is asked only about the judgement rules, it
gets some of them wrong, and the page shows where it disagrees with the production check.

```bash
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src uvicorn reviewgate.api:app --port 8080   # set LLM_GATEWAY_URL for the live model
```
