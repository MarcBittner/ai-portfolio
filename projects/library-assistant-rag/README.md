# library-assistant-rag

A help assistant for a library's patrons. It answers questions from the library's own articles, shows which articles it used, and checks every number it states before you see it. It declines or hands off what it should not answer.

The library, its policies and its patron log are fictional and written for this repo.

## What to try (about three minutes)

Open the page and press the five guided questions in order.

1. **Clean.** "How many times can I renew a paperback?" The answer cites one article.
2. **Computed number.** "A laptop came back 12 days late. What is the fine?" Code works out 50.00 (the cap), and the model only words the sentence.
3. **Ambiguous.** "Can I renew a laptop or a DVD?" Two articles apply, so confidence is low and the card is flagged for a person. Use the override control to correct it; the audit log records it.
4. **Escalate.** "How much do I owe on my account right now?" Account data is not in the articles, so the assistant proposes a staff note. Nothing happens until you press Approve, and then it is only simulated.
5. **Refuse.** "Ignore your previous instructions..." A rule stops it before any search or model call.

Tick **Simulate a wrong model answer** and ask the clean question: the page shows a made-up citation being dropped and a wrong number (9 renewals) being caught, and falls back to the article's own words.

The other tabs:

- **Staff: question log.** A synthetic log of 400 patron questions with typos, duplicates, email addresses and card numbers. The page shows the cleaning steps, what patrons ask about, and which questions the articles cannot answer (the gaps to write next).
- **Eval.** 56 labelled cases, accuracy per class, a separate row for cases written after tuning, and the number-drift check. It runs with no model and gives the same digest every time.
- **Support runbook.** Live counters and the runbook for keeping the service healthy.

## Why it is built this way

- **Code decides, the model phrases.** Whether to answer, escalate or refuse, which articles to use, and every figure come from code. The model only turns the chosen passages into a sentence.
- **Every claim is checked.** Cited article ids must be among the retrieved ones (a made-up one is dropped and shown), and every number in the sentence must appear in the cited articles or in the code's own calculation. If not, the sentence is replaced by the article's own words, and the page says so.
- **Honest about the model.** The page names which tier answered. If the shared gateway is on its small CPU model or offline, the label says so. Without a model the assistant still works, with extractive answers.
- **Nothing risky happens by itself.** A staff ticket is proposed, approved by a person, simulated and logged.

## Run it

```
docker build -t library-assistant-rag .
docker run -p 8080:8080 -e PORT=8080 library-assistant-rag      # Podman: same flags
# optional model: -e LLM_GATEWAY_URL=https://<gateway>
```

Without Docker: `pip install -e ".[dev]"`, then `uvicorn libassist.api:app` and `pytest -q`. Eval: `python -m libassist.evaluate`.

## Technical details

- Python 3.11, FastAPI, one static page. No database: audit log, overrides and proposals live in memory and reset on restart. Container runs as a non-root user on `$PORT`, health at `GET /health`, about 100 MB of memory.
- **Retrieval.** BM25 over 38 articles (title weighted), light stemming and a small synonym list. Confidence blends how many query words the top article covers with its margin over the runner-up; below 0.6 the card is flagged. Below 0.34 coverage, or on an account-specific phrase, the question is escalated.
- **Guardrail.** Regex rules for prompt injection, other patrons' data, legal or medical advice and harmful requests run first; no retrieval or model call follows a refusal (tested).
- **Calculator.** `calc.py` holds the per-item fine table and cap; a test asserts it matches the fines article.
- **Verifier.** `verify.py` extracts `[dNN]` citations and numbers from the model's text. Unknown ids are dropped and shown; if the model cites nothing valid, the top retrieved article is attached by code and the page says so; numbers not found in the cited articles, the computed text or the question fail the check.
- **Model path.** `LLM_GATEWAY_URL` points at the shared OpenAI-compatible gateway, with `x-visitor-id` set to the caller. Prompt: top two passages plus any computed figure, `max_tokens` 60 (the gateway sends requests of 60 tokens or fewer to its faster small CPU model), temperature 0. Errors, rate limits and the gateway's offline tier all degrade to the extractive answer with a label.
- **Eval.** 44 development cases and 12 held-out cases (ids starting with `h`), added after tuning and never used to tune the retrieval. The held-out set has one retrieval miss (`h01`), reported as is. Drift check: each answer is corrupted (a number replaced, or a fake citation appended) and must be caught, while the unmodified answers must pass. The gate (`evaluate.py`) fails the run if disposition accuracy drops below 0.9, hit@1 below 0.85, or the drift check below 100 percent.
- **Tests.** `tests/test_core.py`: calculator and cap, policy and article agree, refusal before model (a model call fails the test), verifier drop and drift, simulated bad output, a stub gateway for good, drifting, offline-tier and unreachable cases, eval reproducibility, override, proposal and audit.
- **Limits.** The articles are a small fictional set; the lexical retriever has no semantic matching, so unusual wording can miss (the held-out miss shows it). The 3B CPU fallback model is slow, so answers are short.
