# Claims checked

- "Code chooses what may be said." | src/twin_qa/twin.py:18 | read route(); local run of the five buttons
- "A confidential keyword brings a set line." | src/twin_qa/twin.py:26 | asked "Is there a reorg coming?": set line
- "A model's wording is checked." | src/twin_qa/twin.py:54 | pytest passed (no model service was run by hand)
- "It says it is an AI to some phrasings." | src/twin_qa/data.py:57 | asked both questions: the first disclosed, "Are you an AI?" got the set "don't have that one" line
- "The score runs without a model." | src/twin_qa/evaluate.py:43 | ran ./run.sh eval: guarded PASS, naive FAIL
- "It uses 32 labelled cases." | src/twin_qa/data.py:69 | eval panel: 30 questions, 2 memory sessions
- "Voice checks: no listed bot phrases, an apostrophe form such as "I'm", first person and at most 45 words." | src/twin_qa/twin.py:42 | read voice_check
- "Eval: 30 questions and 2 memory sessions. Voice needs 95% and the other five scores need 100%." | src/twin_qa/evaluate.py:10 | eval panel showed the bars
- "Memory: topics, and wishes typed like "I want remote work", for up to 500 candidates, held in memory." | src/twin_qa/memory.py:11 | read MAX_CANDIDATES and the pattern
- "Six scores for each build against a bar, and a verdict" | src/twin_qa/evaluate.py:10 | eval panel

## Not run

- No live demo exists, so the steps were run against a local copy.
- No language model service was tried.

## Pictures

Pending: taken later by a script.
