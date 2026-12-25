# Claims checked for the README

- "It starts on **Pen test finding lands 10 weeks out**, and the core platform squad is loaded to 140%." | src/enrollment_desk/domain.py:60 | live page and probe: 140%
- "**The same five checks judge every plan.**" | src/enrollment_desk/kit.py:58 | model, rule planner and risky plan on the live page all showed the five checks
- "**A model gets up to two attempts.**" | src/enrollment_desk/kit.py:71 | tests/test_app.py: blocked twice, tries 2
- "**The server refuses to approve a blocked plan.**" | src/enrollment_desk/api.py:89 | live page and tests: approving a blocked plan returns 409
- "**The rule planner tries the allowed combinations.**" | src/enrollment_desk/domain.py:154 | read the code; eval 3 of 3 planner cases pass
- "**Capacity:** engineers times weeks times 0.75, in engineer-weeks." | src/enrollment_desk/domain.py:74 | read the code
- "**Gates:** the assistant needs a 95% pass rate on its eval to ship planned work, and a move may not empty a squad." | src/enrollment_desk/domain.py:139 | eval cases at 94 and 95; read the move check

## Not run
- A model call against a local gateway: none here. A model plan was seen on the live address.

## Pictures
- pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
- none
