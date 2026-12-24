# Questions and answers

## 1. Why does no agent do the checking?

Whether these steps reach that result on this build has an exact answer. Plain code gives the same verdict every time and has no cost for each answer. A model has two small jobs elsewhere: picking one of five candidates and wording a repair. Code can reject both.

The live demo runs without a model, so its replies are the ones the test measured. One run of the same 30 questions with a small model (3 billion parameters) picking the answer, on 2026-12-23: 2 wrong, 5 declined, 4 asked first, 19 right, and about 10 seconds for a reply instead of under one. Repeat it with `answer-replay eval --with-model`.

Files: `src/answer_replay/replay.py`, `src/answer_replay/llm.py`, `tests/test_model_checks.py`.

## 2. How do you know that repaired steps are right?

The search finds a route. Different code then carries out the finished text on the new build, checks the goal, and checks that nothing outside the answer's own list changed. The two share no code for moving through the app, and a test sets them against each other on random maps. A person still approves the result. It is only as right as the map.

Files: `src/answer_replay/search.py`, `src/answer_replay/judge.py` (`walk`), `tests/test_search_properties.py`.

## 3. What does a comparison of the words miss?

Answers where every control name still exists but the answer no longer works. In the sample library the comparison passes 7 of the 10 that need attention. In two of these every step can still be carried out and it ends in the wrong place, and one of the two is about a stolen phone. In the other five a control moved to another screen or is now shown to some customers only.

Files: `src/answer_replay/judge.py` (`words_only`), `tests/test_verdicts.py`.

## 4. What happens with 50,000 answers and 400 builds?

A replay is one pass for each answer, build and kind of customer. Passes share nothing, so they can be split across workers. This tool runs them in one process. Only answers that touch a changed screen need a new run, but the tool does not do that yet: it replays all of them.

Measured on the development machine with `answer-replay bench`, including the searches needed for the verdicts:

- 24 answers of the sample library, 96 replays: 18 ms
- 5,000 answers of a generated library, 20,000 replays: 2,797 ms

The generated answers are short random walks on the same small map. A larger map makes the searches slower, and each search has a limit. When it meets the limit, the verdict is "not checked", not "not possible".

Files: `src/answer_replay/check.py` (`bench`), `docs/benchmark.json`.

## 5. When does it refuse to answer?

- The best match does not reach its goal on that exact build, or not for this customer.
- The search score is under the floor that was set on the first 30 test questions.
- The build is not in the library.
- Two questions, or fewer if nothing useful is left to ask, did not settle which answer fits. Then it hands over to a person.

Each refusal is recorded as a gap with the question, so a person can write or approve the missing answer. Each visitor has an own copy of the library, and it keeps the newest 50 gaps.

It does not refuse often enough yet. On the 30 questions it was not adjusted on, the result is 3 wrong, 5 declined, 4 asked first, 18 right. One of the wrong ones is "left my phone in a taxi and I need the number shut off", which gets the steps for moving a number. The steps are verified, but they answer another question, because the search matches words and not meaning.

Files: `src/answer_replay/serve.py`, `src/answer_replay/tuned.py`, `src/answer_replay/evaluate.py`.
