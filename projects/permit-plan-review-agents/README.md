# permit-plan-review-agents

A building plan has to be checked against a pile of rules before anyone may build: setbacks, building height, exit doors, corridor widths, how far you walk to get out, whether a wheelchair fits. A reviewer does this by hand across drawings and spreadsheets, and the same mistakes come back with every resubmission.

This demo does that check with three specialist agents running in parallel on a small invented building (one lot, one floor, seven rooms). Code does every measurement and decides every verdict. A model is allowed to do one thing: word the comment to the designer, and its sentence is thrown away if it leaves out a number or makes one up. Every finding points at the exact element on the plan. The building, the code and every number are invented.

**Live:** https://permit-plan-review-agents.demo.tanglement.ai

## Try it (about three minutes)

1. Press **Run review** on Rev A. Three agents run at once and report nine problems. Click *Door clear width, D4*: the door lights up on the floor plan, with the clause it breaks and the measured and required numbers.
2. Tick **Agents crash and retry** and run again. The timeline shows each agent failing and retrying; the nine findings are the same.
3. Tick **Egress agent is down** and run. The result is **INCOMPLETE** and names the agent that never finished. A dead agent is never read as "nothing wrong".
4. Untick it and press **Resume or replay**. Only the egress step runs; the other two come back as *cached*. Press it again and nothing runs at all.
5. Switch to **Rev B** and run it. The project remembers Rev A: seven findings fixed, one nobody touched, one new (the roof went up 4.5 ft), and the ramp is now within 2% of the limit, so it is no longer a violation but a *judgment call* for a human.
6. Click a finding and press **Word this with the model**. The answer is labelled with the tier that wrote it. If the sentence misses a number it is rejected, and the page shows the rejected text next to the template that replaced it.

## Why it is built this way

- **Code decides, the model words.** Setbacks, walking distance, door widths and occupant loads are small tested functions. A wrong number in a review comment costs more than a plain sentence, so the model sentence is accepted only if it states both numbers and contains no other.
- **A failed check is not a pass.** If an agent cannot finish, the review says what was not looked at. The same rule applies to retries: they are bounded, they back off, and a step that is already finished is never run again.
- **One project, many revisions.** Findings have stable ids (a hash of rule and element), so a resubmission can be compared with the last one: fixed, still open, new, changed.
- **Hard cases go to a person.** Within 2% of a limit the system does not decide. It says so.
- **Evidence you can click.** Each finding carries the sheet, the clause, the element, the measured and the required value.

## Technical details

- Stack: TypeScript (strict) on Node 20, Node's own HTTP server and test runner, plain JavaScript front end with SVG plans, no database; state is in memory per browser session. A production system would put the run memo in Postgres and the steps in a queue such as Inngest, which gives the same step semantics.
- `src/rules.ts` the twelve rules in three groups, verdicts with a 2% judgment band, setbacks, shortest walk to an exit (Dijkstra over door points; rooms are convex rectangles), reachable exits, occupant load. `src/engine.ts` step runner: memoised steps keyed by run, bounded retries with exponential backoff, a concurrency limiter, injected faults. `src/workflow.ts` fan-out over agents, fan-in, status, revision diff, model wording. `src/llm.ts` shared gateway client (`LLM_GATEWAY_URL`, `max_tokens` 60, temperature 0) and the number check.
- Evaluation: `npm run eval` runs 35 offline cases: 15 verdicts at and around each limit, geometry on hand-measured shapes, the full finding list of both revisions, the revision diff, five durable-workflow properties (retry, outage, replay, resume) and six model sentences to accept or reject. Expected values were worked out by hand from the code text, not produced by the code under test. It exits non-zero on any failure and runs in CI.
- What is not here: no drawings, IFC or BIM files are read. The model of the building is a small JSON document; the demo is about the review workflow, not about parsing plans.
- Without `LLM_GATEWAY_URL` the model button is hidden and everything else works.
- Run: `npm ci && npm test && npm run eval && npm run build && npm start` (port from `$PORT`, default 8080). Container: `docker build -t permit-plan-review-agents . && docker run -p 8080:8080 permit-plan-review-agents`; `GET /health` returns 200. Memory limit 192 MB in `oracle.conf`.
