# master-schedule-repair-desk

A school's master schedule is a puzzle that breaks every term: a teacher goes part-time, a lab closes, someone is on leave. This demo is the repair desk for that moment. A fictional high school has 28 course sections across 7 rooms and 7 periods, 96 students asking for 576 course seats, and 8 teachers. A rule checker finds exactly what a disruption breaks and how many students lose a seat. It lists the legal repairs ranked by that number. A language model then picks one and drafts the note to teachers, and code checks both answers before anything is applied.

Everything is invented. Nothing here is real school data.

**Live:** https://master-schedule-repair-desk.demo.tanglement.ai

## Try it (about three minutes)

1. **Schedule and repair.** The base schedule has no conflicts and every request has a seat. Tick **Lab 2 is closed**: three sections lose their room and the seat count falls.
2. Press **Suggest a repair**. Code lists the five best legal moves with the number of requests left unmet if you stopped there and if you finished the repair. The model chooses one letter; the page says whether it matches the solver's first choice. Press **Apply the model's pick**, then repeat until the red cells are gone.
3. Untick it and tick **Ms Green is on leave**, then **Suggest a repair**. Nobody else is certified for Spanish, so the desk offers nothing and says a person must decide. Stopping is the intended result.
4. After a repair, open **Notice to teachers** and press **Draft notice**. Code rejects a draft that names a room, section, teacher or number that is not in the repair, or that makes a promise.
5. **Check the checks** shows the rule tests, a table of six disruptions repaired two ways (ranked versus naive), and the answer guards.

## Why it is built this way

- **Code decides, the model chooses among options code produced.** The checker, the seat count and the list of legal moves are plain functions. The model can only name a letter from that list; a letter that was not offered is refused and nothing is applied.
- **Stopping is a result.** When no certified teacher is free or no suitable room is open, the desk lists no moves. The evaluation counts a wrong move on those cases as a failure.
- **Ranked beats naive, and the table shows it.** The best few moves are re-ranked by where a greedy finish ends, not by the next step alone. The first-legal-move baseline leaves more students without a seat in four of the six disruptions.
- **Honest labels.** The page shows which tier of model answered. An offline answer is not used; a failed or rejected answer leaves the solver's ranking standing.
- **Small on purpose.** One container, no database; the ticked disruptions and applied repairs live in the browser and are replayed and re-checked by the server on every request.

## Technical details

- Python 3.11, FastAPI, one static page. `GET /health` for the host; `PORT` selects the port.
- `msr/engine.py`: hard constraints (teacher and room double-booking, certification, availability, leave, room type, closed rooms, teacher load) and first-come student placement with a backtracking search per student. `options()` enumerates (period, room, teacher) moves for the first violating section and keeps only moves that fix it and add no violation; `_finish` rolls the best six forward greedily to rank them. `replay()` rebuilds state from the scenarios and applied moves and refuses any move that is not a legal option at that point.
- `msr/draft.py`: prompts, the `pick=B` parser, and the notice check (every section code, room, name and number in the draft must appear in the facts; promise words and drafts that name nothing are rejected).
- `msr/gateway.py`: one call to the shared LLM gateway (`LLM_GATEWAY_URL`); the answering tier is shown in the UI. On the CPU tier the first call can take up to a minute; identical guided requests are served from the gateway cache.
- Evaluation: `GET /api/check` and the last tab. Six disruptions in three classes (repairable, partly repairable, no legal repair); the gate requires zero open problems on repairable cases, no move on cases with no legal repair, and ranked never worse than naive.
- Data: `msr/data.py` and `msr/schedule.py`. The baseline schedule was found by hill-climbing until every request was seated.
- Run locally: `pip install -e .[dev] && pytest -q && uvicorn msr.api:app --app-dir src`. Deploys to Oracle with `scripts/deploy-oracle.sh master-schedule-repair-desk`.
