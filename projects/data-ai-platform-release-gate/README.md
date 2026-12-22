# data-ai-platform-release-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://data-ai-platform-release-gate-demo.tanglement.dev

![release gate screen with seven open security findings](docs/screenshot.png)

A hardware test team wants its sensor readings in the data lakehouse and an AI assistant that answers from its procedures. Someone owns the platform and has to say yes or no. This demo shows that decision: it lists what the security team would flag and by when, crashes the data stream on purpose to see what comes back, tests the assistant, and only then lets the request move from dev to staging to prod. All data is invented.

## Try it

1. Press **Run replay drill**. It says FAIL: 1137 duplicate readings and a 26.4 s recovery against a 26 s target. The table under it shows operator names in clear.
2. Press **Run assistant tests**. 3 of 5 pass: the assistant reads an HR-only record and answers a question about a person's medical clearance.
3. Press **Promote to next environment**. It is blocked, and every reason is listed.
4. Press **Use platform template**, then **Run replay drill**, **Run assistant tests**, and **Promote to next environment** twice. The request reaches staging, then prod.
5. Untick **Private VPC endpoint**, run both tests again and press **Promote to next environment** twice. Staging accepts a medium finding. Prod does not, and names SEC-03.

## Why it is built this way

- Passing results are tied to one version of the request. Change any setting and the drill and tests must be run again, so an old pass cannot carry a new change.
- The server recomputes every result at promotion time. A browser cannot claim a pass it did not earn.
- A finding has a severity and a fix-by date (high 5 days, medium 15). High stops staging; anything open stops prod.
- The assistant tests run against a small offline stand-in, so the same request always gets the same result.

## Technical details

- Python 3.11 and FastAPI (`/docs`), SQLite for the replay drill, one static page with no build step.
- The request renders to Terraform (Kinesis, IAM, KMS, VPC endpoint, Bedrock guardrail), a Databricks Asset Bundle and Unity Catalog SQL. These files are shown, not applied.
- Replay: 12,000 readings, a crash at 9,137, a 20 s restart, 200 readings a second arriving and 1,000 a second processed. Recovery time is computed from that model, not measured on a real stream.
- Tests cover each control and its fix, the drill, the assistant cases, the promotion rules and input validation.
- Not included: any AWS or Databricks connection, a real language model, sign-in, and storage between page loads.

```sh
docker build -t release-gate . && docker run -p 8080:8080 release-gate
```
