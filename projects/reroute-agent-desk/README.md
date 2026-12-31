# Cargo reroute desk

An agent that works out what a closed port hits, plans a diversion, checks the plan against an ontology of cargo and
port rules, and stops for a person before it sends anything. Everything in it is made up.

- Stateful graph with conditional edges, a re-plan loop, a step budget and a human checkpoint (`graph.py`, `agent.py`).
  The same nodes compile under LangGraph and give the same run (`tests/test_langgraph.py`); the hosted demo uses the
  small runner, not LangGraph.
- Adaptive routing: multi-hop graph walk for impact questions, hybrid search (BM25 and trigrams) for document questions.
- Corrective retrieval: grade, rewrite once, decline rather than guess. Semantic cache for read-only answers.
- Ontology with subclass rules: what is required of hazardous cargo is required of a lithium battery.
- Instructions hidden in a document are quarantined. Ten evaluation cases score precision, recall and grounding.
- Read-only subset of MCP (`/mcp`) and A2A (agent card, `message/send`).

The router, planner and grader are deterministic code where a model would sit. A model is only asked to word the
handover note, and code drops a note that adds a name or number.

```
pip install -e '.[dev]' && pytest -q
uvicorn reroute.api:app --app-dir src --port 8080
```
