# Claims

- "A query is checked before it runs, and a failing one is not run." | src/graphpath/cypher.py:103 | pressed Run query on the prefilled query: refused, nothing run; read run()
- "The query engine reads the graph and has no write step." | src/graphpath/cypher.py:104 | read execute(); added DETACH DELETE to a query: refused
- "The model's wording passes a name match before it is shown." | src/graphpath/retrieve.py:122 | read graph_answer; grounding() accepted "Orrin Electronics is not in Taiwan; Acme Corp is in France."
- "A model query that fails gets one retry, then the rule planner takes over." | src/graphpath/retrieve.py:141 | pytest test_model_query_rejected_then_rules passed
- "Shows up to three notes by weighted word overlap, and the names of the wanted kind in them" | src/graphpath/retrieve.py:36 | asked the sample questions
- "Ten hand-labelled questions of one, two and three steps, plus query checks" | src/graphpath/evaluate.py:8 | pressed Run evaluation
- "Data: 27 nodes and 35 relationships, with one plain note for each relationship." | src/graphpath/graph.py:20 | counted len(graph.LABEL_OF) and len(graph.EDGES)
- "Evaluation: text retrieval scores 2 of 3 on one-step questions, 0 of 4 on two and 0 of 3 on three." | src/graphpath/evaluate.py:36 | python -m graphpath.evaluate
- "The graph answers all ten with the rule planner, so no model is measured." | src/graphpath/evaluate.py:44 | python -m graphpath.evaluate: graph 3/3, 4/4, 3/3
- "Paths: the page draws up to 14 and counts the rest." | src/graphpath/static/index.html:64 | read paths()

## Not run

Nothing in Try it was run on the live address: this session's network refuses that host. The steps were run in a browser on the app started locally with no gateway, so no real model wrote a query.

## Pictures

Pending.

## Unsure

Nothing.
