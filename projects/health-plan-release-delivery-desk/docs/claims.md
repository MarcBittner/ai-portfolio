# Claims checked

- "Code picks the member action." | src/plandesk/agent.py:71 | read: decide() has no model call; llm.py is used only by /api/update
- "Shipping reruns the cases on the server." | src/plandesk/agent.py:128 | app run: refused with 8 of 15 failing, then shipped with 18 of 18
- "A failing case, or an approver name under three characters, refuses the release." | src/plandesk/agent.py:133 | pytest test_ship_is_refused_with_failures_or_no_approver passed
- "Expected results are written apart from the build." | src/plandesk/agent.py:94 | read expected() and decide()
- "Drafts get a few checks." | src/plandesk/llm.py:24 | pytest test_draft_with_new_number_or_promise_is_refused passed
- "Forecast: for each promise the app replays 2,000 futures, sampling the squad's last eight weekly throughput figures, and reports the week by which 85 percent finish." | src/plandesk/delivery.py:8 | read RUNS, CONFIDENCE and board(); pytest passed
- "Delivery measures: from a fixed list of 37 invented changes, weeks 7 to 12 against weeks 1 to 6." | src/plandesk/delivery.py:31 | len(delivery.CHANGES) printed 37
- "six promises, three health plans and a fourth added by settings only, and 18 member cases." | src/plandesk/agent.py:7 | app run: 15 cases, 18 with the fourth plan
- "On "Spanish language ride booking", press Move 4 items later twice." | src/plandesk/delivery.py:84 | app run: 24 days late, then 17, then 10

## Not run

- Nothing in Try it was skipped.

## Pictures

Pending: taken later by a script.
