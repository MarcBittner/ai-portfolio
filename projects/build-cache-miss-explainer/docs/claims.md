# Claims

- "Code decides what missed and why." | src/cachewhy/core.py:148 | pytest: each ticket gets its expected cause.
- "A model draft with unknown digits is dropped." | src/cachewhy/reply.py:28 | pytest test_model_reply_with_invented_number_is_rejected.
- "The limit: runs of digits are compared one by one, digits from the customer's message are allowed, and the wording can still change the advice." | src/cachewhy/reply.py:28 | check("It takes five minutes, run docker prune, we promise.", "x 95") returned None.
- "No change is an answer." | src/cachewhy/reply.py:21 | Live bump ticket: "No fix advised".
- "The first ticket is already open." | src/cachewhy/static/index.html:64 | Live page.
- "The cache breaks at line 3, so packages are installed again, and the fix takes the estimate from 3 min 37 s to 2 min 2 s." | src/cachewhy/tickets.py:3 | Live page and python -m cachewhy showed the same.

## Not run

- "Reword with a language model": not pressed, no gateway here.
- Try it step 5 in a browser: the same input was run through analyze().

## Pictures

- Pending.

## Unsure

- Nothing.
