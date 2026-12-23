# queue-incident-root-cause-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://queue-incident-root-cause-desk-demo.tanglement.dev

![a duplicate-reminder incident with the proposed fix replayed](docs/screenshot.png)

A security training platform sends campaigns and reminders through queues. When emails arrive late, arrive twice or lose their results, the on-call engineer has to find which part of the chain failed, fix it in Terraform, and make sure a monitor pages next time. This app does that for three incidents and replays the same traffic against any change. All data is invented.

## Try it

1. Open the page and press **Learners get the same reminder twice**. **Root cause** names the queue's visibility timeout, and **Duplicate sends** under **Try a change** shows 6,000.
2. Press **Use proposed fix**. The **Terraform change** shows the new values, the chart gets a flat green line, and duplicates drop to 0.
3. Press **Back to incident settings**, type `360` in **Visibility timeout (s)** and press **Replay traffic**. That one value also stops the duplicates.
4. Look at **DataDog monitors**. The batch-time monitor pages at minute 15, 26 minutes before the first customer ticket.
5. Press **Click results are missing from reports**. The cause moves to DynamoDB write capacity, with 115,588 messages dead-lettered until you press **Use proposed fix**.

## Why it is built this way

- The cause is worked out from signals in time order, not stored with each incident, so changing a setting can change the answer.
- A fix counts only if the same traffic replayed against it has no long wait, no duplicates and nothing dead-lettered.
- Each monitor is run against the incident to show when it would have paged. A monitor that stays silent says so.
- The setting names are the Terraform variable names, and a test fails if the app and `infra/` drift apart.

## Technical details

- Python 3.11 and FastAPI (`/docs`), with a plain HTML and JavaScript page.
- `src/rootcause/sim.py` steps an SQS, Lambda and DynamoDB chain one minute at a time for an hour. It is a simplified model, not AWS: no cold starts, no partial batch failures, no DynamoDB burst capacity or autoscaling.
- `infra/` holds the Terraform for the SNS topic, both queues, the function, the table and the four DataDog monitors. It passes `terraform validate` and has not been applied to an account. The function package is an input.
- Tests (pytest, run in CI): each incident fails for its stated cause, the fix holds, a monitor pages before the ticket, messages are conserved, and the monitors match the Terraform.
- Not included: connections to AWS or DataDog, sign-in, saved history.

```sh
pip install -e . && uvicorn rootcause.api:app --port 8080
```
