# ad-infra-cost-board

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ad-infra-cost-board-demo.tanglement.dev

![cost visibility screen](docs/screenshot.png)

Serving targeted ads runs on a lot of cloud capacity and a few large vendors. This board is for the engineer who owns that bill. It shows what each team and service costs per million ad decisions, follows each saving until the bill proves it, checks infrastructure changes against agreed standards, and writes the page leadership reads. All data is invented.

## Try it

1. On **Cost visibility**, find **Untagged spend**. In the row *second log search cluster*, pick a service under **Owning service** and press **Assign tags**. The tagged share goes from 81.9% to 85.6%.
2. Open **Savings tracker**. On *Move segment builds to job clusters* press **Agree with team**, **Start work**, then **Verify on the meter**: $21,500 is counted as verified. Do the same on *Cut unused custom metrics*: the meter shows $3,900 of $13,000, so it is not counted and goes back to the team.
3. Open **Standards**. The hand-written change shows **7 checks failed**. Choose *Bid gateway, built from the shared module* and press **Check plan**: all 7 pass.
4. Further down, set **Hourly commitment ($)** to 500 and press **Model commitment**. Coverage reaches 100%, and it now costs $83,583 a month more than buying on demand.
5. Open **Executive summary** for the facts and the recommendations built from the current numbers. **Reset sample data** starts over.

## Why it is built this way

- A saving counts only when the bill shows at least 75% of the estimate. An estimate is a plan, not money.
- The standards live in one file, `standards.json`. The Terraform module reads it to refuse a bad plan, and the checker reads it to catch changes written without the module, so the two cannot disagree.
- The recommended commitment is the largest saving that stays inside the coverage band. Covering everything means paying for capacity that sits idle at night.
- No language model. Every figure and sentence comes from code, so a number in the summary can always be traced.

## Technical details

- Python 3.11 and FastAPI (API docs at `/docs`), one static page with plain JavaScript.
- Terraform 1.9 with the AWS provider: `terraform/modules/ad_service` (launch template and autoscaling group with preconditions) and two examples. The checked plans in `src/adcost/plans` are `terraform show -json` output from those examples, cut down to the planned resources.
- `src/adcost/engine.py` holds the cost rollups, unit costs, the commitment model (720 hourly values, one flat 28% discount) and the savings stages.
- Tests (pytest) cover that team, service and vendor totals agree, the tagging and savings rules, both plans, and the commitment arithmetic.
- State is in memory: visitors share it and a restart resets it.
- Not included: live billing or vendor connections, sign-in, applying any change to a cloud account. The post-change meter readings are part of the sample data.

```sh
docker build -t ad-infra-cost-board . && docker run -p 8080:8080 ad-infra-cost-board
```
