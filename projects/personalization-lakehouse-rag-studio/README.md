# Personalization on a lakehouse

A platform that connects people with opportunities lives or dies on two things: the data under the recommendations, and whether anyone can see why an item was recommended. This demo builds the whole chain in a small, readable form: a bronze, silver and gold lakehouse written in SQL, a hybrid recommender that gives a reason for every item, a vector search over a playbook, and an agent that answers questions by choosing between those tools.

**Live:** https://personalization-lakehouse-rag-studio.demo.tanglement.ai

All data is synthetic: 40 members, 32 opportunities (open roles, live sessions, mentors, projects) and about 560 clean view, save and apply events.

## Try this (about 3 minutes)

1. **Ingest batch 1**, then **Add batch 2**. The table shows how many rows each batch brought, which rules sent rows to quarantine (missing member, unknown opportunity, bad action, unknown member) and how many re-sent events were merged instead of counted twice.
2. Pick **U001** and press **Hybrid**. Each recommendation names its reason: members with similar history, or tags the member already engages with. Press **Popularity only** to see the baseline. Pick **U041**, a new member with no events: the list says it fell back to popularity.
3. Press **Run offline evaluation**. Each member's last event is held out, every gold table is rebuilt from the rest, and the hit rate at five is compared with the popularity baseline. The hybrid ranking roughly doubles it.
4. Under **Ask the lakehouse**, press a question. Each maps to one reviewed read-only SQL statement, shown with its result. An unrelated sentence is refused.
5. **Vector search**: ask for what happens to a new member. The Cold start passage comes first, with its similarity.
6. **Ask the agent**: "How should retrieval chunk documents?" picks the playbook search; "What should U003 look at next?" picks the recommender; "Which opportunities are most popular?" picks a reviewed SQL question. The tool and its input are shown, and so is who worded the answer.

## Why it is built this way

- **Gold tables are SQL over silver**, so a recommendation can be traced to the events behind it, and a bad batch is visible as quarantined rows rather than as a strange list.
- **Three signals, one place for the weights**: co-occurrence from similar members, tag affinity from the member's own actions, and popularity. A new member gets popularity only, and the page says so.
- **The ranking has to earn its place**: the offline evaluation compares it with popularity on held-out events; a change that lowers the hit rate should not ship.
- **The agent never writes SQL.** It chooses from reviewed tools. A language model only words the answer from the retrieved passages or rows; if the model is missing or ignores them, the extracted passage is shown and the page says no model text was used.

## Technical details

- Python 3.11, FastAPI, SQLite (stdlib). Tables: `bronze_events`, `silver_events`, `quarantine`, `gold_popularity`, `gold_member_item`, `gold_cooccur`, `gold_member_tag`; rebuilt per request set from the seeded generator, kept in memory.
- Event weights: view 1, save 2, apply 3. Hybrid score = 0.5 co-occurrence (normalised by the geometric mean of item popularity) + 0.35 tag affinity + 0.15 popularity.
- Vectors are hashed bag-of-words with bigrams (1024 dimensions, signed hashing, cosine, exact scan over 12 passages). They are lexical, not a neural embedding; at larger scale the scan moves to an approximate index in a vector database.
- The model is reached through `LLM_GATEWAY_URL` (the shared gateway); its text is dropped if it does not use the retrieved facts. Recommendations, SQL and retrieval never depend on it.
- Run: `pip install -e ".[dev]" && uvicorn plakehouse.api:app --port 8080`; tests: `pytest -q`; lint: `ruff check src tests`.
