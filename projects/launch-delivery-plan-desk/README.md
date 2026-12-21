# launch-delivery-plan-desk

A working desk for the person who owns a customer's AI deployment from scoping to adoption. It does three jobs, and each one answers a question a delivery lead gets asked every week.

1. **Plan.** Paste a scoping table (milestone, accountable owner, weeks, what it waits on, success measure). The desk builds one integrated plan: start and end weeks, the critical path, the launch week. It refuses to call a plan committable when a milestone has no owner or no success measure, waits on something that is not in the plan, or sits in a circular dependency.
2. **Track.** Paste the week's updates (percent done, blocked or not, a note). Each milestone gets green, amber, red or done by comparing progress with what the plan expected by now, and by checking whether anything it waits on is slipping. The launch date is re-forecast from the pace actually observed.
3. **Review.** The desk writes the delivery review: launch confidence out of 100 with every deduction listed, the risks (each with its source), the decisions that need an owner by a given week, and the same review in Spanish for the customer and English for the internal team.

The sample is a pilot of an AI voice assistant for a retail bank's Spanish-speaking contact centre, with a security review, telephony and CRM integration, a 40-agent pilot, agent training and a phased launch.

## Try it (about 3 minutes)

1. Press **1. Build the plan**: eight milestones, the critical path, launch in week 16.
2. Press **2. Review week 6**: the security review is blocked, integration is behind, and launch is forecast four weeks late. Confidence is low and each deduction is listed.
3. Press **3. Customer review in Spanish**: the same facts, worded for the customer.
4. Press **4. Same programme, on track**: nothing blocked, confidence 100, "go".
5. Press **5. A plan that cannot be committed**: missing owner, missing measure, unknown dependency and a dependency loop, each named by line.
6. Edit any cell in the tables (move a duration, remove an owner, change a percentage) and run again.

## Why it is built this way

- **The rules decide; nothing is guessed.** Health, forecast and confidence come from the rules in `review.py`, and every risk names the update or dependency it came from.
- **A plan with a gap is not a plan.** Missing owners and measures are errors, not warnings.
- **No model, no key, no network.** The review is deterministic, so the same inputs always give the same review and the tests can pin it.

## Run locally

```bash
cd projects/launch-delivery-plan-desk
./run.sh setup
./run.sh serve     # http://127.0.0.1:8031
./run.sh test
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step; in-memory only. Container: `Dockerfile`, serves on `$PORT`, `GET /health`.
- `plan.py`: pipe-table parser that reports every bad line, topological scheduling (start = latest end of predecessors), cycle detection, critical path walked back from the launch week.
- `review.py`: expected percent is linear between a milestone's start and end; amber at 10 points behind or when a predecessor is slipping, red at 25 points behind or when blocked. Forecast end = now + remaining work at the observed pace (floored at a quarter of planned pace), never before a predecessor's forecast end. Confidence = 100 minus 15 per red, 5 per amber, 10 per blocker, 5 per missing update, 4 per week of slip; at least 80 is go, 55 to 79 go with conditions, below 55 not ready.
- `api.py`: `GET /api/samples`, `POST /api/plan`, `POST /api/review` (refuses an uncommittable plan).
