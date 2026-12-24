# What stands behind the README

- "The line at the top reads: 7 booked, but 2 would be accepted." | tests/test_verdict.py:96 | pytest, and Reset sample data pressed in the running container; counted by hand from the seven calls
- "The meeting turns to **Ready for the AE** and the count goes to 3." | tests/test_verdict.py:99 | pytest, and both answers pressed in the running container
- "The page says when to call again: 30 June 2027." | src/meetingcheck/verdict.py:196 | by hand: contract to 30 September 2027 less 3 months; same date on the page
- "**Quill Street Paper** is no longer cancelled." | src/meetingcheck/verdict.py:56 | Fewest employees set to 30 in the running container; the buyer said 35
- "Six checks, with the buyer's sentence and its line" | src/meetingcheck/verdict.py:32 | counted on the page for each sample meeting
- "What the rules found stays." | src/meetingcheck/verdict.py:35 | pytest with a local model server; AI findings are only added to the list
- "The quote must be in that line, the buyer must have said it, and code reads the date or number from it." | src/meetingcheck/ai.py:74 | pytest with invented quotes, rep quotes and forged findings from the browser
- "When no model is connected or its answer is unusable, the page says "Read by rules" and the verdict stands." | src/meetingcheck/main.py:86 | container run without a model, with a dead address and with a local test model
- "Up to 20,000 characters and 400 turns a call." | src/meetingcheck/reading.py:9 | requests over both limits get a 422 with a readable sentence
