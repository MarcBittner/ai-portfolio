# Graph RAG path tracer

Some questions can only be answered by joining two facts. "Which products depend on this supplier?" needs the note that says the supplier makes a part, and a second note that says the part goes into a product. Text retrieval finds the first note and stops, because nothing in the second note mentions the supplier.

This app answers the same question both ways, side by side. On the graph side a language model writes a Cypher query, code checks the query before it runs, and the answer shows every path that supports it. The supply chain (suppliers, parts, products, customers, regions) is invented.

**Live demo: https://graph-rag-path-tracer.demo.tanglement.ai**

## Try it (about three minutes)

1. The page opens on **Which products depend on Orrin Electronics?** Text retrieval on the left returns three notes about the supplier and finds no products. The graph on the right returns three products, each with its supplier → part → product path.
2. Click **Ask the model to write the query**. The label shows which model wrote the query and on which tier. If its query breaks the schema (an unknown label, a relationship pointing the wrong way, a name not in the graph) it is rejected with the reason and the model gets one retry; after that the rule planner writes it, and the page says so. The model's wording of the answer is only shown if every entity it names lies on a returned path and every answer item is named.
3. Try the three-hop sample (**which regions does the Irrigation Pump IP-40 depend on?**) and the one-hop sample, where text retrieval does fine.
4. In **Write or break a query yourself**, run the prefilled query: it is refused because `PART_OF` does not run from a supplier. Fix it, or add `DETACH DELETE`: write clauses are refused before anything runs.
5. Click **Run evaluation**: hand-labelled questions by hop count, text retrieval against graph retrieval, plus validator cases.

## Why it is built this way

- **The model proposes, code decides.** The model writes the query and phrases the answer. Code checks the query against the schema, runs it, and checks the wording against the paths. A query that does not pass is never run.
- **Every answer carries its evidence.** The paths are the citation, so a reviewer can check an answer without trusting the model.
- **Read-only by construction.** Write and procedure clauses are refused by the parser, not by asking the model nicely.
- **Measured by hop count.** One score over all questions would hide the point: text retrieval does fine on one hop and fails on two or more.
- **Works without a model.** The rule planner covers every question shape the schema allows, so the demo and the evaluation run offline and give the same numbers every time.

## Run it

```bash
pip install -e ".[dev]"
uvicorn graphpath.api:app --reload                               # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn graphpath.api:app  # with a model
python -m graphpath.evaluate                                     # per-class scores, exit 1 if the graph path regresses
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page with no build step.
- `graph.py`: 27 nodes and 35 relationships, and one plain-English note per relationship. Text retrieval searches those notes, so both sides see the same facts.
- `cypher.py`: a read-only openCypher subset: one `MATCH` path of 1 to 3 relationships with one named anchor anywhere in the path, `RETURN [DISTINCT] x.name`. Checks: query shape, labels, relationship types and directions against the schema, exactly one anchor that exists in the graph with that label, and a bound return variable. The executor walks out from the anchor in both directions and returns every matching path. It runs in memory; the queries are standard Cypher syntax.
- `retrieve.py`: text retrieval is IDF-weighted keyword overlap over the notes, top 3. The rule planner maps (anchor label, wanted label) to a path template. The model gets the schema and one example and must reply with the query only; a rejected query is sent back with the validator's reasons once.
- Model access goes through the shared free LLM gateway (`LLM_GATEWAY_URL`). If no model answers, or it answers on the offline tier, the rule planner answers and the page says so.
- Evaluation (`evaluate.py`): 10 questions labelled by hand from the notes, in three classes (one, two, three hops), and 6 validator cases. Current numbers: text retrieval 2/3, 0/4, 0/3; graph 3/3, 4/4, 3/3; validator 6/6.
