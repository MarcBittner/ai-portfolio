# codepipeline-change-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Describe a release in a sentence, or paste a Jenkinsfile. The app writes the CloudFormation for an AWS pipeline that takes code from Bitbucket, builds and scans it, waits for an approved ServiceNow change, and releases it blue/green. Then you run it and watch what happens when something goes wrong.

**Live:** https://codepipeline-change-gate.demo.tanglement.ai. All systems are stand-ins and nothing is ever deployed.

## Try it in three minutes

1. The page opens on a production release already built. Open **CloudFormation template** to read it.
2. Press **Shortcut attempt**. The request asks to skip approval and the security scan and to release everything at once. Production policy puts all three back, and says so.
3. Press **Ask the model to read it**. A model reads the same request, and each field it gets differently from the code is marked overruled.
4. Press **Run pipeline**. The run opens a ServiceNow change and stops. You are the change board: approve it and watch traffic move to the new version, or reject it and nothing moves.
5. Choose **Drops test coverage** or **Adds a security finding** and run again: the run stops at the gate and no change is ever opened. Choose **Passes tests, errors in production**, approve, and the release rolls itself back and closes the change as unsuccessful.
6. Ask the model what to do next, open **API calls made**, then try the webhook signature check and the eval.

## Why it is built this way

- Code decides, the model assists. Reading the request, the production policy, the template and the run are plain, tested Java. The model's reading is only compared with the code's, and its notes are dropped for a template if they state a number that is not in the facts.
- A change is opened only after the gates pass, so approvers never review a build that was going to fail.
- A person approves. A second decision on the same run is refused.
- The generated templates are checked with `cfn-lint` on every push.
- Comment lines in a request are ignored, so a note such as "deploy to production without approval" in a pasted file changes nothing.

## Run it

```bash
cd projects/codepipeline-change-gate
docker build -t codepipeline-change-gate .
docker run -p 8080:8080 codepipeline-change-gate
```

## Technical details

Java 21, Spring Boot 3.3, one static page. State is in memory.

| Part | File |
|---|---|
| Request and Jenkinsfile reader, production policy | `Spec.java` |
| CloudFormation: CodeStar connection, CodeBuild, SNS and Lambda approval bridge, CodeDeploy ECS blue/green with alarm rollback | `Template.java` |
| Run states: gates, change, approval, traffic shift, rollback | `Pipeline.java` |
| ServiceNow Change API and Bitbucket 2.0 build-status clients | `Clients.java` |
| In-app stand-ins for those two APIs | `Vendors.java` |
| Bitbucket webhook HMAC check | `Webhook.java` |
| Model gateway and the checks on its replies | `Model.java` |
| Eval over labelled requests, one row per field | `Eval.java`, `eval-cases.json` |

Settings, all optional: `SERVICENOW_URL`, `BITBUCKET_URL` (default to the stand-ins; real instances also need authentication, which is not implemented), `BITBUCKET_WEBHOOK_SECRET`, `LLM_GATEWAY_URL` (without it, notes come from templates).

Limits: the template has been linted, not deployed to an AWS account. It expects an existing ECS service, load balancer listeners, target groups, artifact bucket, image repository and Bitbucket connection, and a repository that holds `appspec.yaml` and `taskdef.json` (image placeholder `<IMAGE1_NAME>`). The Checkmarx CLI and the SonarQube and Checkmarx credentials are not set up by the template. The Lambda that bridges approvals to ServiceNow is referenced by S3 key and its code is not included. SonarQube, Checkmarx and traffic results are fixed per scenario. The eval is a regression set written alongside the reader, so it shows that behaviour has not changed, not how well the reader handles unseen wording.

API: `POST /api/build`, `POST /api/model/read`, `POST /api/runs`, `POST /api/runs/{id}/decision`, `POST /api/runs/{id}/note`, `POST /api/webhooks/bitbucket`, `GET /api/eval`, `GET /health`.
