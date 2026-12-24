# Claims

- "The model does not decide the result." | src/ztaccess/engine.py:238 | read: engine calls no model; pytest, 28 passed
- "A reply with a new number written in 0 to 9 is thrown out." | src/ztaccess/llm.py:55 | pytest tests/test_llm.py; live demo showed an unclear reply with grounded numbers, the stated limit
- "Ready needs two things." | src/ztaccess/engine.py:245 | read full(); live demo steps 1 to 4
- "A written deal-breaker settles the verdict." | src/ztaccess/engine.py:228 | live demo step 4: Disqualify early
- "The demo works with no model." | src/ztaccess/llm.py:77 | pytest with no gateway set
- "Pairs of user and resource that can connect fall from 344 to 123, and the policy is ready." | src/ztaccess/engine.py:106 | engine.full for brightloom: 344, 123, ready
- "The diagnosis traces three apps that will not open to one name lookup fault." | src/ztaccess/engine.py:182 | live demo step 2
- "12 labelled scenarios, with expected and found causes, and the verdict and readiness reached" | src/ztaccess/evaluate.py:42 | live demo Eval tab: 12 labelled scenarios
- "The second command serves on port 8040." | src/ztaccess/api.py:35 | ran uvicorn on 8040 and fetched /health

## Not run

- `pip install -e ".[dev]"`: the dependencies were installed in a separate environment.

## Pictures

pending

## Unsure

none
