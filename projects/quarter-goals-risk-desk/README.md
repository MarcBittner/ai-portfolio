# quarter-goals-risk-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A team lead's desk for one quarter: four goals, five engineers, three open questions that need product, design or analytics, and a list of problems nobody has taken yet. Every choice costs someone's days, and the desk shows the cost at once.

**Live:** https://quarter-goals-risk-desk-demo.tanglement.ai. The team and the numbers are synthetic.

## Try it in three minutes

1. Under **Issues**, press **Raise and resolve** on Ben's overload. The desk moves a task to someone with room and says which.
2. Under **Decisions**, pick "CSV and Parquet" for the export. Eli takes nine more days and the goal's confidence moves.
3. Pick "Keep every page, dedupe" as well. Eli is now over capacity and a new issue appears. Raise it: nobody has room, so the answer is a scope cut for product, not a quiet reshuffle.
4. Press **Write the weekly update**. The wording comes from a model when one answers, and every number in it is checked against the plan. A model that states a number the plan does not hold is replaced by a note written by code, and the page says so.

## Why it is built this way

- Goals carry a confidence figure that code works out from named causes (unowned tasks, open decisions, owners over capacity, slow reviews, no alert), so "at risk" always comes with the reason.
- A decision records its trade-off: the days added, who weighed in, and the risk accepted. Choosing the costly option can push an owner over capacity, which is the point.
- Issues are found by rules, not by asking a model. Resolving one does the work and logs it, and says plainly when it cannot.
- The model only words the update. It never sets a figure.

## Run it

```bash
cd projects/quarter-goals-risk-desk
docker build -t quarter-goals-risk-desk .
docker run --rm -p 8080:8080 quarter-goals-risk-desk
```

`LLM_GATEWAY_URL` points the update at a model gateway; without it code writes the update.

## Technical details

- Kotlin 2.0 on JDK 21, the JDK's built-in HTTP server, Jackson for JSON, one static page. No framework, so it runs in a 256 MB container with a 110 MB heap.
- `Plan.kt`: the plan, the capacity and confidence rules, decisions, issue detection and resolution. `Model.kt`: gateway client and the invented-number check. `Main.kt`: routes (`GET /health`, `GET /api/state`, `POST /api/decide`, `/api/resolve`, `/api/brief`, `/api/reset`).
- State is in memory and shared by all visitors; Reset restores the seed.
- Tests (`gradle test`): capacity and confidence rules, decision effects, resolution including the no-room case, the number check, and the server routes.
