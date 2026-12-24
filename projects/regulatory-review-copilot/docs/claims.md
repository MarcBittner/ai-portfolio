# Claims

- "A model's quote is checked against the text." | src/regreview/agents.py:188 | tests with a fake gateway: real quote accepted, fabricated quote rejected
- "The model answer is shown only if its quote is in the cited passage and contains the answer." | src/regreview/agents.py:189 | pytest tests/test_core.py, fabricated quote case
- "The limit: this shows the words exist, not that they answer your question." | src/regreview/agents.py:189 | read the check: only text containment
- "Thin evidence gets no answer." | src/regreview/agents.py:170 | pediatric dose abstained at 37.9% in the app
- "The best passage must reach a score of about 75% on matched key words." | src/regreview/agents.py:170 | read the threshold; same run
- "The limit: some words are left out of the score, a model may cite another passage, and a wrong answer can pass, as when "maximum daily dose before Amendment 2" returns the newer 150 mg." | src/regreview/agents.py:189 | ran the pipeline on that question; the second reader cited a low-coverage passage with a stub
- "Newer versions can outrank older ones." | src/regreview/agents.py:146 | sample size answered 180 with 150 and 120 listed
- "For a question read as asking for a number or date, matching documents of one family are compared and the newest is cited." | src/regreview/agents.py:146 | same run
- "The limit: other wording, or a model's choice, can still cite an older one." | src/regreview/agents.py:146 | second reader: "planned size of the sample" returned 120
- "Some personal data is redacted before indexing." | src/regreview/ingest.py:12 | the bundle list showed redaction notes
- "Patterns replace email addresses and numbers shaped like 123-45-6789 or 415-555-0142." | src/regreview/ingest.py:13 | redact() replaced 415-555-0142
- "The limit: other formats pass, and names stay." | src/regreview/ingest.py:13 | redact() left "123 45 6789" and "(415) 555-0142"
- "Changed setups are scored against a baseline." | src/regreview/evaluate.py:111 | ran the eval tab; three blocked
- "Lower recall or precision, or more false positives, marks a change blocked." | src/regreview/evaluate.py:82 | read gate(); no-rerank and no-abstain-gate blocked
- "The limit: equal overall scores can pass, and after expert cases exist the baseline is rerun from the current setup." | src/regreview/evaluate.py:115 | bm25-only tied and passed; read the extra-cases branch
- "Nine of ten terms fill in, and the pediatric dose goes to the expert." | src/regreview/cases.py:70 | pressed Extract in the app
- "Scores appear for the current setup and five changed ones." | src/regreview/evaluate.py:14 | the eval tab listed six rows
- "Looks for ten key terms and shows a source for each one found" | src/regreview/cases.py:70 | pressed Extract
- "Alongside the four tabs, a source viewer highlights the cited span, and a list shows the nine documents with their scan repairs and redactions." | src/regreview/corpus.py:24 | /health reported 9 documents
- "Limits: the review queue holds 300 items." | src/regreview/store.py:10 | read the cap
- "When the evidence passes the threshold, the model engine sends the question, a few passages and the visitor's address to the gateway." | src/regreview/agents.py:152 | read the request; gateway.py:25 sets x-visitor-id

## Not run

- Live address: refused by this session's network, so the Try it steps were run on a local server of the same code.
- A real model gateway: not available; the model path was run against the test fake.
- tests/walk_ui.py: not run.

## Pictures

Pending. A script adds them.

## Unsure

Nothing.
