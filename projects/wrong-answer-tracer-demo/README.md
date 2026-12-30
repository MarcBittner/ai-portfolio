# Wrong answer tracer

A health app answers a customer's question from their gut test and a library of reviewed notes. When the answer is wrong, this names the step that broke it (sample lookup, retrieval, drafting or clean-up after drafting), and compares all questions before and after a change so a fix that breaks another answer is blocked.

Live: https://wrong-answer-tracer.demo.tanglement.ai

![The page](docs/main.webp)

All data is made up and nothing here is medical advice. No model is called: a deterministic stand-in drafts the answers, so each fault can be repeated. The sentence check is word overlap plus wording rules and can miss a paraphrase.

- `src/tracer/pipeline.py`: lookup, BM25 retrieval, drafting, clean-up
- `src/tracer/checks.py`: judges each step from its recorded output
- `src/tracer/api.py`: FastAPI endpoints and the page

```
pip install -e ".[dev]"
pytest -q && ruff check .
uvicorn tracer.api:app --app-dir src
```
