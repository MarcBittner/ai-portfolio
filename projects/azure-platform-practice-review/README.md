# azure-platform-practice-review

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://azure-practice-review-demo.tanglement.dev

![scorecard of four teams against the platform standards, with the 90 day plan](docs/screenshot.png)

Someone who takes over cloud operations has to say, within weeks, how safe the current Azure setup is and what to fix first. This demo scores each product team against written platform standards, orders the gaps into a 90 day plan that fits the team's time, and applies the same standards to the next change before it ships. The teams, their settings and their costs are invented.

## Try it

1. On the **Review** tab, find the **Quoting** row and press the number under **Secrets**. You see the setting that holds a password, why it matters and the Terraform that fixes it.
2. Set **Engineer days per month for this work** to 8 and press Tab. The plan is rebuilt and a **Does not fit in 90 days** list appears.
3. Press **Check a change**, keep **Terraform plan with problems** and press **Check change**. It is **Blocked**, with 2 blocking gaps and 1 warning.
4. In **Example** choose **Azure pipeline that passes** and press **Check change**. It reads **Passed**. You can also paste your own plan or pipeline file.
5. Press **Standards**, set **SEC-1** to **advisory**, then press **Review**. Open gaps fall from 31 to 29 and critical gaps from 4 to 2.

## Why it is built this way

- The checks read what Terraform and Azure Pipelines already produce, so teams do not fill in a questionnaire that goes stale.
- The review and the change check share one list of standards. A team cannot be blocked by a rule the scorecard does not show.
- The plan takes critical gaps first, then the cheaper ones, inside a monthly limit of engineer days. A list nobody has time for is not a plan.
- A standard can be advisory before it is required, so a new rule can be introduced without stopping releases.

## Technical details

- Python 3.11 and FastAPI (`/docs` lists the API). Plain HTML and JavaScript. No database: nothing you paste is stored.
- Input: `terraform show -json` output for `azurerm` resources, including child modules, and Azure Pipelines YAML. Recovery and ownership facts (restore test date, on-call, runbook, availability target) are sample data.
- In a pipeline: `python -m platreview check plan.json azure-pipelines.yml` exits 1 when blocked and 2 when a file cannot be read, and marks each gap in the Azure DevOps log.
- Tests: pytest over the checks, the plan ordering, bad input, the API and the command line exit codes.
- Not included: a live connection to Azure, pipeline templates pulled in from other files, Bicep (only Terraform plans), sign-in, saved history. The checks are a starting set, not a full security audit, and no AI model is used.

```sh
docker build -t azure-platform-practice-review . && docker run -p 8080:8080 azure-platform-practice-review
```
