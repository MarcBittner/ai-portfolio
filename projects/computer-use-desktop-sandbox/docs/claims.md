# Claims

- "In the **Eval** tab, compare four ways of operating the screen on three goals and four app versions." | src/desktop_sandbox/eval.py:19 | Eval table read on the live demo
- "Code checks what a step expects." | src/desktop_sandbox/agent.py:181 | read check_expect and the built-in GOALS steps; ./run.sh test 29 passed
- "Built-in goals give each step an expected result, and a miss the agent cannot repair fails the run." | src/desktop_sandbox/agent.py:30 | each step in GOALS carries expect; live demo button 2 repaired a miss
- "A model plan is tried on a scratch screen first." | src/desktop_sandbox/agent.py:171 | read make_plan and dry_run
- "It picks among three goals by keywords, so it can do something other than what you typed." | src/desktop_sandbox/agent.py:75 | second reader: a "delete the report" goal ran the download
- "A person can take the screen." | src/desktop_sandbox/service.py:110 | live demo button 3: agent click refused with the message
- "The server trusts the label on each request, so it is not access control." | src/desktop_sandbox/api.py:122 | read the act handler: the body's "as" picks the actor
- "A cached recipe needs no planning call." | src/desktop_sandbox/service.py:125 | ./run.sh eval and live demo: cached runs showed 0 planning calls
- "Plans with exact names pass 6 of 12 and with healing 12 of 12." | src/desktop_sandbox/eval.py:20 | ./run.sh eval
- "Recorded coordinates alone pass 3 of 12 and with repair 12 of 12." | src/desktop_sandbox/eval.py:20 | ./run.sh eval
- "On an unchanged layout, the eval's repeat runs of the three goals count no perception calls." | src/desktop_sandbox/eval.py:68 | ./run.sh eval: perceptions 14 -> 0

## Not run

- Try it was done on the live demo. Run it was run on a copy of the folder; serve was checked with GET /health.
- No model gateway was available, so the model planner was read, not run. The SDK tests were not run.

## Pictures

pending

## Unsure

