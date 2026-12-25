# Cloud Budget Guardrail

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloud-cost-guardrail.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

Cloud bills grow quietly until a team is over budget at month end. This app forecasts each
team's spend, points at the waste behind it, and checks a request for more capacity against
what the team has left.

**Live demo: [cloud-cost-guardrail.demo.tanglement.ai](https://cloud-cost-guardrail.demo.tanglement.ai)**

All teams, resources and costs are invented.

![Team budgets with month-end forecasts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-cost-guardrail/docs/main.webp)

## Try it

1. On **Budgets**, two teams are projected over budget, and ml-research is one. The demo is shared, so press **reset it to the start** at the foot of the page first.
2. On **Requests**, press the sample `Add 4 g5.2xlarge for 10 days for ml-research`, then **Check against the budget**. It is denied.
3. Open **Findings**, then the idle GPU finding for ml-research. Press **Draft remediation**. The page says whether a model or built-in text wrote it.
4. Press **Approve**, then **Apply (simulated)**: refused, because four resources exceed the limit of three. Press **Split into change sets**, then approve and apply both parts. The team's forecast falls from $62,063 to $48,863.
5. Send the same request again. It now needs approval. Switch **Viewing as** to team payments and open the address of that ml-research finding again: refused.

## Screens

| Screen | What it does |
|---|---|
| Budgets | Spend so far, month-end forecast and status for each team |
| Findings | Idle nodes, old unattached volumes, untagged resources and spend spikes, with change control |
| Requests | A capacity request in plain English and the policy's decision |
| Eval | Detection, request reading, decisions and the draft checker against labelled cases |
| Audit | Requests, approvals, splits, applies and grants, for the finance view |

## How the AI is kept honest

- **Forecasts and decisions come from Go code.** The model drafts fixes and reads requests. The limit: when the rules parser cannot read a request, the model's reading of team, size and length is what the policy judges.
- **A change to more than three resources is not applied.** A finding also needs an approval first. The limit: there is no login, and whoever views a team can approve its change.
- **A denied request cannot be granted.** The limit: the decision is made when the request is sent and not checked again, so several requests that each fit can together pass the budget.

![A request held for approval after the idle nodes were removed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-cost-guardrail/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> S[Go server with HTML templates]
  S --> C[Spend data and forecast]
  S --> R[Findings, policy and change control]
  S --> P[Request rules parser]
  S -.optional.-> G[Chat-completions gateway]
  G -.-> V[Draft and reading checks]
```

## Stack

| Layer | Choice |
|---|---|
| App | Go 1.22, standard library |
| Pages | HTML templates rendered on the server, with a small script |
| AI | A chat-completions gateway if you set one |
| Data | Seeded data, held in memory |
| Tests | Go tests and `go run ./cmd/guardrail eval` |
| Container | Docker, distroless image |

## Run it

Needs Go 1.22 or newer.

```bash
cd projects/cloud-cost-guardrail
go test ./...
go run ./cmd/guardrail eval
go run ./cmd/guardrail      # then open http://localhost:8080
```

Set `LLM_GATEWAY_URL` to use a model. The request names no model.

## Technical details

- **Forecast:** the month is paused on day 18 of 30. Spent so far, plus the last seven days' average for the days left, plus granted requests, minus applied savings. Above 90% of budget is "at risk", and above 100% is "projected over".
- **Findings:** among tagged resources, idle means use above zero and under 10% at a cost of at least $100 a day, and an orphaned volume is unattached and at least 30 days old. A spike needs the last three days to be at least 1.5 times the earlier level and $50 a day higher, and one where idle cost is at least 80% of the rise is not listed.
- **Policy:** an instance type with no price is not allowed. GPU types are for ml-research. The policy denies a parsed count outside 1 to 64 or a parsed length outside 1 to 90 days, and a forecast over budget. A number typed with a comma or minus sign can be misread, so check the reading shown with each request. Otherwise, above 90% or above $5,000 this month needs approval. Only the days left in the month are charged.
- **Request reading:** when the rules and the model can both read a request, the rules' reading is used.
- **Privacy:** the gateway receives your request text or the finding's facts, plus a visitor id taken from your address or the forwarding header.
- **Sharing:** one state per server, so visitors see each other's changes.
- **Limits:** request text up to 300 bytes after trimming. The viewing choice is a cookie, not authentication.
- **Not included:** real cloud billing data and real changes to resources.
