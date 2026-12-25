# Claims

- "Match rules are judged by what the agent does." | src/profilebench/suite.py:22 | live demo, ticking the phone rule failed T4
- "An unclear caller goes to a person." | src/profilebench/agent.py:64 | T4 and T6 hand off with default rules
- "When the words pick the order or case topic, a number that matches no profile, or more than one, is handed off." | src/profilebench/agent.py:66 | tests/test_bench.py, live demo 8 of 8
- "Policy answers come from an article." | src/profilebench/agent.py:56 | live demo zipper question quoted KB-2
- "A model may only reword." | src/profilebench/agent.py:117 | live demo showed "model wording, figures checked"
- "Limit: the eight calls are fixed and cover only the sample data." | src/profilebench/suite.py:5 | counted CALLS
- "six match rules you can tick, with precision, recall and a count of profiles that mix two people." | src/profilebench/resolve.py:41 | counted RULES
- "All calls pass and match recall rises from 88% to 100%." | src/profilebench/resolve.py:100 | live demo
- "13 source records from four streams, nine orders, four cases and four articles, all in `data.py`." | src/profilebench/data.py:5 | counted rows
- "Limit: a shared word can pull in a paragraph that does not answer the question." | src/profilebench/retriever.py:40 | "Do you sell tents in my size" returned the boots exchange paragraph

## Not run

Nothing: the Try it steps were walked on the live demo, the commands in a new virtual environment.

## Pictures

Pending.

## Unsure

Nothing kept.
