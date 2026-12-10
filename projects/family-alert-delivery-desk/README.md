# family-alert-delivery-desk

A school closes early and every family has to know within five minutes. This shows which families the alert would miss, why, and the smallest change that fixes it.

**Live:** https://family-alert-delivery-desk.demo.tanglement.ai (made-up district, nothing is sent, no sign-in)

## Try this (about three minutes)

1. The page opens on an early dismissal sent while the district newsletter is still going out. Almost nobody hears in time: the alert is stuck behind 16,000 newsletter messages.
2. Press **Try the recommended fix**. A priority lane for urgent alerts brings it back above 99%. The tile "The tradeoff" shows what it cost: the newsletter finishes later.
3. Pick **The text carrier slows to a crawl**. Tick **Double the dispatch workers**: nothing improves, because the carrier is the bottleneck. A second carrier fixes it.
4. Pick **App notifications stop arriving**, then click any family in the list to see each attempt. Apply the fix and the same family is reached on the next channel they agreed to.
5. Press **Draft the superintendent update** for the plain-language version, and **Ask the model for a plan** to see a model's proposal checked by the simulation.
6. Run the eval at the bottom.

## What it shows

- **Backpressure you can see.** Alerts and routine mail share dispatch workers and provider rate limits. A full channel queue slows the dispatcher down instead of growing without limit.
- **Status per family, not an average.** Each family has a language, the channels they agreed to, and a log of every attempt. Families with no working contact are listed for a phone call instead of being counted as delivered.
- **An error budget in plain terms.** The promise is 99% of families within five minutes. The page shows how much of the month's allowance of late families one alert uses up.
- **The simplest fix that works.** Every combination of changes is simulated and the smallest one that meets the target is recommended. On an ordinary day the answer is to change nothing.
- **Code decides, the model advises.** A model can propose a plan and draft the update for leadership. The simulation accepts or rejects the plan, and a draft containing a number that is not in the results is thrown away. The page works without any model.

## Run it

```bash
./run.sh setup
./run.sh serve    # http://127.0.0.1:8047
./run.sh test
./run.sh eval     # prints the table and writes eval-report.md
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to use a model.

## Technical details

- Python 3.11, FastAPI, one static page. State is in memory.
- `sim.py`: discrete-time simulation, one tick per 10 seconds, 30 minutes, 3,000 seeded families. A dispatcher (250 jobs a tick) feeds one queue per channel (app, text, email, voice), each drained at its provider's rate; channel queues are capped. Without a priority lane everything is first in, first out. A failed send is retried twice on the same channel, or moved to the next consented channel when fallback is on.
- `planner.py`: runs all 16 combinations of the four changes; picks by fewest changes, then fewest texts through the second carrier. `judge` scores any proposed plan the same way. Approval of a plan that misses the target is refused.
- `ai.py`: the model's plan must be JSON using known change ids; its leadership draft may only use numbers present in the computed facts. The gateway reports which model tier answered and the page shows it.
- `evaluate.py`: 5 cases x 5 family lists. The expected fix for each case comes from the fault injected, not from the planner. It also reports that adding workers alone fixes none of the failure cases, and that no plan sends on a channel without consent. Results: [eval-report.md](eval-report.md). This measures the planner against this simulation, not against real traffic.
- A real system would put the queues in a managed queue service and the per-family log in a relational database keyed by (alert, family, channel), so a retry cannot send twice.
- Deploy: Dockerfile, `$PORT`, `GET /health`, 256 MB.
