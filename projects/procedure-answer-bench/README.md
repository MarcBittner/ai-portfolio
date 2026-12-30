# Procedure answer bench

Live: https://procedure-answer-bench.demo.tanglement.ai

Can a worker trust an answer taken from the site manuals?

- Ask a question, get the steps quoted from one section, with manual, revision, section and page
- Questions the manuals do not cover get no steps
- Replaced revisions are left out; an instruction planted in a document is removed and shown
- A ranking view shows why a section was chosen
- A bench of 18 hand-written questions counts retrieval, grounding and answers separately, by kind of question, and gates a settings change against the release settings

Python, FastAPI, plain JavaScript. No language model: search is BM25 plus hashed character trigram vectors, with a rerank by question coverage. All data is made up. Nothing is stored.

    ./run.sh setup && ./run.sh test && ./run.sh serve
