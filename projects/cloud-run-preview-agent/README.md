# cloud-run-preview-agent

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://cloud-run-preview-agent-demo.tanglement.dev

![an agent run stopped by a failed deadline check](docs/screenshot.png)

A team that handles medical claim disputes wants every pull request to get its own test environment before anyone reviews it. An agent can do that routine work, but it must not open a service to the internet, copy patient data or leave environments running. This agent plans the environment, fixes what it is allowed to fix, checks the new code, and stops for a person at the right moment. All data is invented.

## Try it
1. Choose **#102 Compute the IDR filing deadline in the dispute API** and press **Run the agent**. The agent finds that the service would be public, closes it and plans again. A deadline check then fails: the code skips weekends but not federal holidays.
2. Press **Push the fix commit**. Both deadline checks pass. Press **Approve and promote** to see traffic move in steps of 10%, 50% and 100%.
3. Press **Write the PR comment** to get a short comment for the pull request. The screen says whether a model or the fixed template wrote it.
4. Choose **#103 Draft payer letters from real claim history** and press **Run the agent**. It asks for a copy of the production database, so the agent deploys nothing and waits.
5. Press **Use synthetic data instead**. The preview is now ready for review. Tick any box under **What the preview asks for** and press **Run the agent** to see how the gate answers.

## Why it is built this way
- The preview is deployed before review, with 0% of traffic. Reviewers then judge running code, and a failed check costs them no time.
- The agent may only fix problems that have one safe answer: a public URL, a missing expiry, too many instances. Who sees patient data is a person's decision.
- The policy gate reads the Terraform plan, not the request. It judges what would actually be created.
- A model may write the comment, but code rejects a draft that leaves out a finding or a failed check. It never decides what gets deployed.

## Technical details
- Terraform 1.9 with the Google provider: Cloud Run services, a runtime service account, invoker bindings, and a synthetic database or a Cloud SQL clone.
- Python 3.11 and FastAPI. One static page, no build step.
- Plans are real `terraform plan` output for all 48 requests the page can make, produced by `scripts/make_plans.py` and committed. The page reads them, so it does not run Terraform itself.
- The gate also runs as a command for a pipeline: `python -m previewagent.gate plan.json` exits 1 on any finding.
- Tests cover every plan against the gate, the agent's stops, promotion and the comment check. CI also runs `terraform fmt` and `validate`, and fails if a committed plan no longer matches the configuration.
- The agent follows written rules. Not included: a connected cloud account (apply, traffic and teardown are simulated), a GitHub webhook, sign-in. The "production database" is only a name in the plan.

```sh
docker build -t cloud-run-preview-agent . && docker run -p 8080:8080 cloud-run-preview-agent
```
