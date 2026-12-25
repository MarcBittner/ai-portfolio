# Claims for review

## Bold claims

- "The search is parsed, not guessed." | src/sourcedesk/boolean.py:26 | local calls: "llm))" and "NOT" raised errors; "llm or graph" and 'llm""' were accepted and matched nothing in "llm work"
- "Qualified means each requirement has public text behind it." | src/sourcedesk/core.py:28 | read meets(): profile text is one of the traces; live demo showed the button enabled for a qualified person; test covers the not-ready brief
- "Code checks the model's message." | src/sourcedesk/ai.py:12 | live demo returned the template with "Model draft did not name their work"; a stub draft with "200k dollars" was accepted
- "A failed draft gives the template." | src/sourcedesk/ai.py:44 | tests pass for the failed checks; read the no-work and no-endpoint branches
- "A reply rate comes with a 95% range." | src/sourcedesk/core.py:119 | live demo: 11% (6% to 22%) and 31% (21% to 44%), p = 0.008

## Numbers

- "Change **Replies** for message B to 9 and score again: it now says to keep testing and about how many sends are needed." | src/sourcedesk/core.py:132 | ran on the live address: "Keep testing ... about 1015 sends per message"
- "The draft must contain the title of the person's work and the role, stay within 110 words and avoid a "$", "£" or "€" just before a digit, "salary" and "guarantee"." | src/sourcedesk/ai.py:12 | read the four checks
- "The test names a winner when p is below 0.05." | src/sourcedesk/core.py:129 | read the condition

## Not run

- Nothing. Try it steps 1 to 5 were run on the live address; install and tests in a copy of the folder.

## Pictures

- pending

## Unsure

- None.
