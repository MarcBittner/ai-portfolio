# aws-llm-workflow-prototype-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://aws-llm-workflow-prototype-lab-demo.tanglement.dev

![prototype and production runs of the same report workflow side by side](docs/screenshot.png)

An analyst wants to know which of this week's 240 field reports need a person now. This demo answers it twice: with a quick prototype, and with the same Python workflow hardened for production, so you can see what the hardening buys. All reports are invented, and the AWS services are in-memory stand-ins.

## Try it
1. Read **The workflow**: five stages (S3, Lambda, DynamoDB, Athena, Bedrock) with the call each one makes.
2. Press **1. Run the prototype**. It stops at report R017, with 223 reports never processed.
3. Press **2. Run the production version**. 234 reports are processed, 3 are retried after a throttle, and 6 bad ones are set aside by id.
4. Tick **let a model word the briefing** and press **2. Run the production version** again. It can take a minute. The label under **Shift briefing** says whether a model wrote it; if the model is busy, the code-written text is shown.

## Why it is built this way
- A script that proves an idea breaks on the first bad record. Retries, repeat-safe writes and a dead-letter queue are what make it usable by someone else.
- Code does the counting. The model only words the briefing, and text with a number or site the run did not produce is rejected.
- The stand-ins use the same call names as the AWS SDK, so moving to real services changes the client setup and not the stage code.

## Technical details
- Python 3.11, FastAPI, one static page.
- `cloud.py` holds the stand-ins (SQLite answers the query in place of Athena), `workflow.py` the two loops and the cost estimate, `llm.py` the model call and its check.
- The cost figure uses assumed list prices. The time saved assumes 2 minutes of hand tagging per report.
- Tests (pytest) cover the stop at the first bad record, the production run, the scoring rules, stored counts and rejection of invented numbers.
- Not included: real cloud accounts, access policies, infrastructure as code, sign-in.

```sh
cd projects/aws-llm-workflow-prototype-lab && docker build -t aws-llm-workflow-prototype-lab . && docker run -p 8080:8080 aws-llm-workflow-prototype-lab
```
