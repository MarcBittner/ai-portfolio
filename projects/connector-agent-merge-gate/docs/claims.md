# Claims

- "A change is judged by what its code does and says." | src/gate/engine.py:54 | pytest -q: 5 passed; CH-102 revision 1 and 2 in the live app give different contract results from running the two files
- "The code runs inside the server process with no sandbox, so this design suits only code you already trust to execute." | src/gate/engine.py:54 | read _run: importlib.import_module and a direct call of transform
- "Spend is compared with the platform's invoice." | src/gate/engine.py:75 | live: CH-102 evidence "Loads $3,850.00. The platform billed $8,150.00."
- "A row booked to the wrong campaign passes." | src/gate/engine.py:80 | run_contract on CH-101 with every campaign_id replaced by "wrong": ok True
- "The security scan is a short list of patterns." | src/gate/engine.py:95 | scan() on plain assignment and log.info of an email: both found
- "Other forms get through, such as a typed assignment or an email copied into another variable first." | src/gate/engine.py:98 | scan() on "api_key: str = ..." and on "e=r['email']; print(e)": both returned []
- "API calls have a budget." | src/gate/engine.py:116 | pytest -q: CH-106 fails only the cost gate
- "Switching a gate off shows what it was holding back." | src/gate/engine.py:138 | engine.board(gates=()): escaped CH-102 to 107 and CH-109
- "It shows **Cleared to merge** as 2 of 9, **Blocked** as 7 and **Wrong spend that would ship** as $0.00." | src/gate/engine.py:138 | live demo tiles
- "Eight changes now clear, the wrong spend reads $5,278.00, and a red line names six defective changes that would merge." | src/gate/engine.py:138 | live demo after Trust agent tests only
- "The **Data contract** evidence says the change loads $3,850.00 while the platform billed $8,150.00." | src/gate/engine.py:83 | live demo, CH-102
- "Revision 2 passes the four gates, **What changed** shows the diff, and **Cleared to merge** reads 3 of 9." | src/gate/engine.py:160 | live demo after Send back to agent
- "Nine proposed changes with their gate results and a verdict" | src/gate/data.py:12 | engine.board(): queued 9
- "Seven first revisions have a defect and two are clean." | tests/test_gate.py:12 | pytest -q: seven changes in the failed map, 9 queued

## Not run

- The run block's last command was run on another port (8767) for /health; the Try it steps were done on the live address.

## Pictures

pending

## Unsure

