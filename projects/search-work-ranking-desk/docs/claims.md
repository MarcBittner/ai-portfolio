# Claims of the README and what backs them

- "The model never ranks." | src/rankdesk/main.py:105 | The only model call is in `ticket.write`, after `plan.build` has fixed the ranks; `plan.py` calls no model. Tried with a fake model: same list.
- "Forcing cannot pass the claims check." | tests/test_build.py:47 | `pytest -q`: a stopped request that is pinned stays stopped. Only the "not worth doing" status can be overruled.
- "The panel expects 394, mostly because AI answers take the rest." | tests/test_build.py:170 | `pytest -q`, and read on the page: 13,089 without AI answers, 789 with them, half of that expected.
- "The request joins the month, which is worth $969 more." | tests/test_build.py:173 | `pytest -q`, and the message on the page after **Check wording**.
- "It costs $5,496 a month and pushes out three jobs." | tests/test_build.py:177 | `pytest -q`, and the red box on the page.
- ""Rewrote 12 guide titles" shows 2,525 extra clicks, but 2,475 came from branded searches." | tests/test_build.py:180 | `pytest -q`. By hand: 4,950 branded clicks after, against 4,950 / 8 x 4 = 2,475 before; other clicks 6,040 against 5,990.
