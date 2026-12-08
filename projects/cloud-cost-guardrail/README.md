# Cloud cost guardrail

A small service that keeps a cloud bill inside per-team budgets. It forecasts each team's month-end spend, finds the waste behind a rising bill, and checks every request for more capacity against what the team has left. A language model drafts the fix and reads plain-English requests, and code checks everything the model says before anyone sees it.

Live demo: https://cloud-cost-guardrail.demo.tanglement.ai

![Budgets page](docs/screenshot.png)

## Try it (3 minutes)

1. **Budgets.** Five teams, one month paused on day 18. Two are projected over budget.
2. **Findings.** Open `idle-ml-research` (four GPU nodes at 4% use, $33,000 a month). Press "Draft remediation". The page says which model answered, and whether the draft passed the checks or the built-in text was used instead.
3. **Change control.** Approve, then Apply: refused, because four resources exceed the limit of three per change. Split it, approve and apply both parts. The team's forecast falls from $62,063 to $48,863.
4. **Requests.** Ask for "4 g5.2xlarge for 10 days for ml-research". Before the fix it is denied; after it, it is held for approval at 96% of budget.
5. **Isolation.** Switch "Viewing as" to team payments and open the ml-research finding: refused.
6. **Eval.** Detection, request parsing, policy verdicts and the draft checker, with per-check numbers.

"Reset" in the footer restores the start. All data is synthetic.

## Why it is built this way

- Money and verdicts come from plain Go code in integer cents. The model never decides a budget.
- Anything with side effects is proposed, approved, then applied (simulated) with an audit entry, and a single change cannot touch more than three resources.
- When the model is down or answers badly, the page still works and says so.

## Technical details

- Go 1.22, standard library only, in-memory state, server-rendered pages with a few lines of JavaScript. Container is a static binary on distroless, about 96 MB limit.
- `internal/costs`: seeded 30-day spend per team and service, resources, forecast = spent + last-7-day mean × remaining days + approved requests − applied savings. Status: on track, at risk (above 90%), projected over.
- `internal/guard/findings.go`: four rules: idle (utilisation under 10%, over $100 a day), orphaned volumes (unattached 30+ days), untagged resources, and a daily-series spike (last 3 days at least 1.5× the earlier mean and $50 a day more). A spike explained by an idle finding is not reported twice.
- `internal/guard/request.go`: price catalog, policy (unknown instance or team, bad count or days, GPU families only for ml-research, deny when the forecast would pass the budget, hold above 90% or $5,000). Only the days left in the month are charged.
- `internal/guard/validate.go`: a model draft is accepted only if it names at least one of the finding's resources, names no other resource id (other teams' ids are called out), and states only dollar figures the code computed.
- `internal/guard/parse.go`: a rules parser reads the request; the model's structured reading is used only when the rules cannot read the text, and a disagreement is reported, never followed.
- Model calls go to a shared gateway (`LLM_GATEWAY_URL`, OpenAI-compatible); the reply's tier and label are shown. With no gateway the built-in text and rules parser are used.
- Viewer scoping: a cookie selects finance (all teams) or one team; findings, drafts, requests and the audit log refuse other teams with HTTP 403. This is a demo of the boundary, not authentication.
- Tests: `go test -race ./...`. Eval: `go run ./cmd/guardrail eval` (seeded problems 4/4 with no false findings and a clean control team, 9/9 request texts, 9/9 verdicts, 7/7 draft checks); it exits non-zero below the floor.
- Run: `./run.sh` or `docker build -t cloud-cost-guardrail . && docker run -p 8080:8080 cloud-cost-guardrail`. `GET /health` returns `ok`.
