# Claims in the README

Run on 2026-12-26 with the sample data and no model connected, unless a line says otherwise.

- "It puts 8,800 t of ore through the crusher by 15:40 and passes the check." | src/hauldesk/planning.py:178 | tests/test_agent.py; by hand: S1 and S2 can bring 5,109 t/h, 4,440 t/h while Ramp B is closed, and the crusher takes 4,400 t/h for 2 hours
- "It is refused: 5 trucks change place, a dispatcher may move 3." | src/hauldesk/agent.py:217 | tests/test_agent.py and the page: T07, T08, T09, T10 and T12 move
- "Three made-up facts are refused, with reasons." | src/hauldesk/agent.py:30 | tests/test_agent.py, scripted reply with seven facts
- "On the 20 labelled lines the rules get 9 right, put 11 to a person and get 0 wrong." | src/hauldesk/evals.py:76 | tests/test_reading.py and the button Run the test set
