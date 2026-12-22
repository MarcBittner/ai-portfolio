# aws-eks-change-review-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://aws-eks-change-review-desk-demo.tanglement.dev

![review queue with a blocked change](docs/screenshot.png)

A platform architect has many teams changing AWS accounts and Kubernetes clusters, and cannot read every line of every change. This desk reads the Terraform plan for each one and says whether it is safe to apply: will it cause downtime, lose data, open a door to the internet, leave a service with no alarm, or cost more. Each finding says which past incident the rule came from, so the review teaches the author. All teams, changes and incidents are invented.

## Try it

1. Open the page. In **Review queue**, CHG-214 is already selected and marked **Blocked** with 8 findings.
2. Click **Apply automatic fixes**. The verdict becomes **Changes requested**, one finding is left (no alarm), and the estimated monthly cost goes up, because a database in two zones costs more.
3. Click **CHG-219 Rename the session table for the EU region**, then **Apply automatic fixes**. It stays **Blocked**: replacing a data store needs a migration plan, not a setting.
4. Click **Check your own plan**, then **Load sample plan**, then **Review plan**. You get the same 8 findings from raw plan JSON. Change `"multi_az": false` to `true` and click **Review plan** again: DATA-01 is gone.
5. Click **Standards** to see every rule, the incident behind it and which open changes break it.

## Why it is built this way

- The review reads `terraform show -json`, not the HCL. The plan says what will actually change, including replacements that look harmless in a diff.
- Rules are plain Java, not a language model. A gate that blocks a deploy has to give the same answer every time.
- Automatic fixes exist only where there is one right answer. Choosing a recovery region, narrowing an IAM policy or migrating a data store stays with a person.
- Cost is shown next to risk, so the price of a safer design is visible during the review.

## Technical details

- Java 21, Spring Boot 3 REST API, a static HTML and JavaScript page. No database: the queue ships with the app and pasted plans are not stored.
- 15 standards across resilience, zero downtime, disaster recovery, security, observability and FinOps. Source: `src/main/java/dev/changereview/Standards.java`.
- `bin/review-plan.sh` is a pipeline gate (needs `curl` and `jq`): `terraform show -json tfplan | REVIEW_URL=<url> bin/review-plan.sh prod-us`. It exits non-zero unless the verdict is Approve.
- Tests: JUnit for each sample change, the automatic fixes, and the HTTP API including bad input.
- Not included: sign-in, saved review history, reading live AWS accounts. Cost comes from a small fixed price table and only compares two versions of a change.

```sh
docker build -t aws-eks-change-review-desk . && docker run -p 8080:8080 aws-eks-change-review-desk
```
