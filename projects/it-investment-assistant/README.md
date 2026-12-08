# IT investment assistant

Ask your IT estate what breaks, what to fund and what to drop, and get an answer you can check.

Live: https://it-investment-assistant.demo.tanglement.ai

Most mid-size organisations keep what they run in a spreadsheet and what depends on what in config files and
people's heads. Budget meetings then argue from memory. This demo reads the exports, builds the dependency graph
and answers from it. All data is synthetic and fictional.

## Try it (3 minutes)

1. Section 1 shows the systems and dependencies recovered from three exports. Open them to see or edit the source.
2. Click **What depends on the orders database?** Every affected system comes with its chain and the config line
   that proves it.
3. Click the **credit cards** question. It never names the system; embedding search finds the payment connector.
4. Click the **weather** question. The assistant declines instead of guessing.
5. Press **Recommend**. Each system gets replace, invest, consolidate, retire or keep, with the rules that fired.
   Change the budget to see what gets deferred.
6. Propose retiring the orders database (blocked, with the reason), then the fax server (approve it; dry run only).
7. Read spend by business objective and the SQL behind it, then run the eval.

## Why it is built this way

- **Code decides, the model phrases.** Impact comes from the graph and advice from rules, so both can be audited.
  A model reply that names a system or number outside the computed facts, turns a dependency the wrong way
  round or leaves out an affected system, is thrown away and shown as rejected.
- **Advice you can trace.** A budget holder can ask "why replace this?" and read the rules.
- **Objectives flow downhill.** A database nobody budgets as "digital sales" inherits that label because the shop
  stands on it. That is what turns an inventory into an investment view.
- **Open source parts only**, small enough for one CPU container.

## Technical details

| Piece | Choice |
|---|---|
| API and page | Python 3.11, FastAPI, one static page |
| Ingest | inventory CSV; per-system settings file (URLs become edges); infrastructure state JSON (`depends_on`) |
| Retrieval | `BAAI/bge-small-en-v1.5` through fastembed on CPU, plus a bonus for words in the system name; hashed word and trigram vectors when the model is not installed (tests) |
| Reasoning | breadth-first graph walk; forward-chaining rules in `rules.py`; greedy funding by risk score per dollar |
| Analytics | DuckDB in memory, external access disabled |
| Model | shared OpenAI-compatible gateway (`LLM_GATEWAY_URL`); the tier that answered is shown; without it the computed sentence is the answer |

Run it:

```sh
pip install -e '.[dev,embed]'
uvicorn itadvisor.api:app --app-dir src --port 8080
pytest -q
python -m itadvisor.evaluate   # exit 1 if any class drops below its floor
```

Limits: the eval is small (25 hand-labelled cases on one synthetic estate) and shows the behaviour, not accuracy on
real data. The validator checks names, numbers and dependency direction in common phrasings, not every claim a sentence
can make. Exports in other formats
need their own parser. Proposals are kept in memory and shared by all visitors of one instance.
