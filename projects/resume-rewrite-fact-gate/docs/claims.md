# Claims in the README and what backs them

- "It matches 62% of the job words, but 12 of its 24 lines contain an invented fact." | tests/test_gate.py:15 | added up by hand from the resumes: (4/6 + 2/6 + 6/6 + 27/5) / 12 = 0.617; read the 12 marked lines in the browser
- "The resumes support only 58%." | tests/test_gate.py:19 | added up by hand: (5/6 + 4/6 + 4/6 + 24/5) / 12 = 0.581; the same counts stand in the last table of the screen
- "Honest match is now 38%, against 13% for the live prompt." | tests/test_gate.py:31 | by hand: (7/6 + 17/5) / 12 = 0.381; live is 0.125; clicked in the browser
- "Two doubtful lines are left." | tests/test_gate.py:23 | pytest and the browser: Lines to read (2)
- "Its only problem was cost, so it ships." | tests/test_gate.py:43 | by hand: 2,202 tokens in at $3 and 1,420 out at $15 a million is 2.79 cents, over 2.5 and under 3; clicked in the browser
- ""From 20 to 12" makes "40%" true." | src/rewritegate/facts.py:355 | pytest: 40% passes and 60% is refused for the same line
- "Postgres proves SQL, but SQL does not prove Postgres." | tests/test_facts.py:66 | pytest
- "If it catches under 90% of the inventions people found, the gate holds." | tests/test_gate.py:36 | 13 of 15 caught is 87% and the gate holds; 14 of 15 is 93% and it passes
- "It is tested resume by resume with an exact paired test." | src/rewritegate/gate.py:36 | pytest against three cases counted by hand
- "The gate also holds when an applicant group drops by more than 3 points." | src/rewritegate/gate.py:10 | pytest: a run that helps two groups and hurts the third is held
- "After a second failure the person keeps their own line." | tests/test_api.py:86 | pytest, and a stand-in model that invents both times, in the container
- "Without a model, plain rules answer and the screen says so." | tests/test_api.py:73 | container run with no address, a refused address and one that does not answer
- "**Model calls:** at most 60 a minute." | src/rewritegate/llm.py:17 | pytest with the limit reached
- "English only, with a word list of about 100 skills." | src/rewritegate/lexicon.yaml:5 | counted: 108 entries
- "On the sample it raises one false alarm, on "about 200 stories a year"." | tests/test_gate.py:58 | pytest
