# community-answer-finder

People in a Slack community ask the same things in different words, and the person running it has to guess what next week's event should be about. This searches the community by exact words and by meaning, answers with the messages it used, and proposes the week's programme from what members are really asking. Nothing is posted until a person approves it.

**Live:** https://community-answer-finder.demo.tanglement.ai (no sign-in)

![A paraphrased question answered from the right thread](docs/screenshot.png)

The community, its product ("Ferncast"), its members and every message are made up.

## Try this (about three minutes)

1. Press **Paraphrase**. "Why am I getting every notification repeated" shares almost no words with the thread about duplicate webhooks, and it still comes first. Switch the retriever to *Keyword only* and search again to see the difference.
2. Press **No answer yet** (it says the question is open instead of inventing a fix), **Not covered**, and **Injection** (refused by a rule). A message in the seed data that tries to give the assistant orders is never searchable.
3. Press **Private channel** as a member, then change *Viewing as* to *Private advisor*. The private thread only exists for the second.
4. Open **New Slack message**, deliver an event, then deliver the same one again. It is indexed once.
5. Open **Plan the week**. Each proposed event lists the threads behind it. Edit a draft, approve it, approve it again: it is not sent twice.
6. Open **Eval** for keyword, meaning and hybrid scores side by side.

## Why it is built this way

- **Code picks the evidence, the model only words it.** A draft that cites a message it was not given, or states a number that is not in its sources, is thrown away and the quote is shown instead. The page says which one you are reading.
- **Two retrievers, fused by rank.** Keyword search is right for error codes and header names; meaning search is right for paraphrases. Fusing ranks avoids comparing two unrelated score scales.
- **Access is applied inside retrieval,** so a private message cannot reach a ranking, a count or a prompt.
- **A person sends.** The agent proposes; approval is a separate, audited, idempotent step. Posting is simulated here.

## Run it

```bash
pip install -e ".[dev]"
uvicorn commfinder.api:app --port 8080
pytest -q
python -m commfinder.evaluate
```

## Technical details

| Part | File | Notes |
|---|---|---|
| Keyword retrieval | `search.py` | SQLite FTS5, BM25, porter stemming, titles weighted 3x |
| Meaning retrieval | `search.py` `embed` | A small hand-built concept vector standing in for an embedding model, so results are reproducible and free. Replacing it changes one function. |
| Fusion | `search.py` | Reciprocal rank fusion, threads as the unit |
| Answers | `answer.py` | Citation and number checks on the model draft; declines when neither similarity nor term coverage clears the bar |
| Event ingest | `workspace.py` | Idempotent on `event_id`, only public channels indexed, incremental re-index of one thread |
| Weekly plan | `plan.py` | Repeated topics, unanswered questions and top show-and-tell posts over 14 days; messages flagged as injection are never indexed |
| Eval | `evaluate.py` | 14 labelled questions in three classes with a per-class gate. Written for this data: a regression gate, not a benchmark. |

State is in memory and separate per visitor. The model is reached through a shared gateway (`LLM_GATEWAY_URL`); everything works without it.

What a production version would change: Postgres with pgvector in place of SQLite and the concept vector, verification of Slack's request signature, and a queue between event receipt and indexing.
