# Claims

- "The calculator does not run code." | src/agent_sandbox/tools.py:29 | POST /tool with __import__('os') was refused
- "It walks the expression's syntax tree and allows numbers (including True and False), signs and six operators." | src/agent_sandbox/tools.py:14 | read the operator table; 1j refused
- "A single exponent above 10,000 is refused, but stacked powers can still run for a very long time." | src/agent_sandbox/tools.py:36 | 9**99999 refused; (9**9999)**9999 did not finish in 15 s
- "A model picks from a fixed list of four tools." | src/agent_sandbox/tools.py:129 | GET /tools
- "An unknown name does not run." | src/agent_sandbox/llm_planner.py:41 | POST /tool with name nope returned unknown tool
- "With native tool calling, argument names and types are checked before a tool runs." | src/agent_sandbox/native.py:57 | read the loop and validate_args; tests passed
- "The other model paths and the tool endpoint do not check types, and some wrong types return HTTP 500." | src/agent_sandbox/agent.py:57 | POST /tool with expression 5, value "x" and start 5 returned 500
- "It needs no model." | src/agent_sandbox/agent.py:94 | POST /run offline with no Ollama returned the rule planner
- "A very long sum can still return HTTP 500, and the planner knows a few question shapes, so a two part question may get only one part answered." | src/agent_sandbox/planner.py:49 | "what is 2+2 and then convert 3 km to miles" only converted
- "One model loop runs at most six tool steps." | src/agent_sandbox/native.py:43 | read native.py, llm_planner.py:36 and the page loop
- "The trace counts 31 days, then takes 20% of that and answers 6.2." | src/agent_sandbox/planner.py:42 | live page with LLM planner unticked
- "One step turns 10 km into 6.213712 mi." | src/agent_sandbox/tools.py:83 | live page with LLM planner unticked
- "A small model can pick wrong arguments. Some show as errors and some give a wrong answer." | src/agent_sandbox/agent.py:57 | live page with LLM planner ticked: start_date was rejected and the chain answer was wrong
- "No key is needed." | src/agent_sandbox/llm.py:207 | ran tests, demo and requests with no key
- "there is no login and no rate limit." | src/agent_sandbox/api.py:68 | read the routes and request model
- "The search knows five facts written in the code." | src/agent_sandbox/tools.py:102 | read the list
- "No database is used and questions are not saved by this app." | src/agent_sandbox/api.py:68 | read all source files

## Not run

- No paid or hosted key was available, so the native tool path was read and covered by tests only.
- The browser path through Ollama on the visitor's machine was read, not run.

## Pictures

- Pending, added later by script.

## Unsure

- The live demo sends questions to a gateway with a small fallback model, so answers with the planner ticked vary between runs.
