# Claims

App: `uvicorn peopleops.api:app` on a local port, driven in Chromium. The model cases used a stand-in gateway that returns a chosen reply.

- "The model does not decide who advances." | src/peopleops/agents.py:119, src/peopleops/agents.py:157 | stand-in gateway answered 99 for the candidate the rules score 65: advance stayed false, gap 34 shown
- "A model reply that claims a skill missing from the CV is thrown out." | src/peopleops/agents.py:137, src/peopleops/agents.py:145 | replies tried: a skill not on the CV, score 140, a list instead of an object; each was rejected with the reason and the rules answer shown
- "Limit: the free-text reason is not checked, so a false sentence there is shown." | src/peopleops/agents.py:140 | reply with "Knows Rust, 20 years" in the reason was accepted and shown
- "It works without a model." | src/peopleops/agents.py:60, src/peopleops/llm.py:37 | no gateway: note "no model gateway configured"; gateway answering from its offline tier: note says so, rules answer shown
- "A worse screening version is blocked." | src/peopleops/evalm.py:29 | GET /api/eval with screen-v2 as current and screen-v1 as candidate: gate false; the other way round: gate true
- "Leadership sees totals, not people." | src/peopleops/mcp.py:16, src/peopleops/mcp.py:34 | as leadership: list_candidates and list_employees refused and audited, record_issues gives counts, okr_dashboard gives totals
- "Limit: the role comes from the `x-role` header, which a caller can set freely." | src/peopleops/api.py:97 | curl with x-role hiring_manager returned rows without any sign-in; an unknown role was refused
- "In the candidate list pick the one marked "(10y)", choose `screen-v1` and press Screen: advance is true." | src/peopleops/agents.py:110 | done in the page: 100 and true, then screen-v2: 65 and false with the flag
- "One webhook creates the employee record, the onboarding plan, five simulated messages and the first two reminders" | src/peopleops/agents.py:160 | pressed Send "offer accepted": five steps in the outbox, then the first two reminders
- "A new event id for the same candidate creates a second employee." | src/peopleops/agents.py:150 | pressed Send "offer accepted" twice: headcount went from 9 to 11
- "An overlap with the person's own leave is not checked." | src/peopleops/agents.py:87 | sent the same approved request twice: approved twice
- "When a gateway is set, the CV facts and the visitor's address are sent to it, without the candidate's name." | src/peopleops/agents.py:63, src/peopleops/llm.py:28 | read the request the stand-in gateway received
- "23 test functions, including rejected model replies through a stand-in gateway." | tests/test_agents.py:79 | counted "def test": 14 and 9; pytest reports 27 passed with parameters

## Not run

- The Try it steps on the live address: the network here refuses it. They were done on a local copy.
- A real model gateway: none was available. A stand-in was used.
- The container image: not built. Local Python was 3.13, the container uses 3.11.

## Pictures

- `docs/main.webp` and `docs/after.webp`: taken from the live page on 2026-12-24.

## Unsure

Whether a model gateway is set on the live demo. The README does not claim it.
