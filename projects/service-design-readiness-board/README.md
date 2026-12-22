# service-design-readiness-board

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://service-design-readiness-demo.tanglement.dev

![design review of a payment service held on open findings](docs/screenshot.png)

A senior engineer who owns a new payment feature has to say whether its design is ready, what to fix first and what it will cost to run. This board reviews a wallet top-up and refund service across all its layers, plans the fixes and records the trade-offs. The service and figures are invented.

## Try it
1. On **1. Design review** the first draft reads **HOLD**, with each finding, the pattern to adopt and a question for the author. Press the **after the review round** and **ready to ship** versions to see **SHIP WITH CONDITIONS** and **SHIP**.
2. Select the first draft again and press **Write review note**. A short note appears with its source named.
3. On **2. Plan to production** press **Build plan for the selected design**. It shows a critical path of 6 days, 37 days of effort and what waits on what.
4. On **3. Capacity and cost** press **Size it** (12 nodes, 1 shard, $1150 a month). Set **Growth factor** to 3 and press it again: 3 shards.
5. On **4. Decision ledger** press **Record decision** to accept the sample, then **Blank the owner and a reason**: it is refused and each gap is named.

## Why it is built this way
- Every check reads a declared fact and names the pattern that closes it, so an author can argue with a rule.
- The plan follows dependencies; the longest chain sets the date, not the longest list.
- The model only words the note. A reply with a figure that is not in the computed facts is dropped for a rules-written note.
- A decision needs rejected options with reasons, scores, an owner and a review date.

## Technical details
- Python 3.11, FastAPI, Pydantic, one static page, no database.
- `checks.py`: 23 checks over eight layers, verdict rules and the plan. `capacity.py`: nodes, shards and cost at 60 % of capacity. `ledger.py`: decision rules. `brief.py`, `llm.py`: the review note.
- Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint for model-written notes.
- Tests (pytest and ruff): each check, thresholds, plan order, ledger refusals, capacity sizing, the number check and the API.
- Not included: assessment of a real system or sign-in. The capacity figures are starting assumptions.

```sh
docker build -t service-design-readiness-board . && docker run -p 8080:8080 service-design-readiness-board
```
