# Change-gated release pipeline for AWS

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://codepipeline-change-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-ED8B00)
![Spring Boot 3.3](https://img.shields.io/badge/Spring_Boot-3.3-6DB33F)

A software team needs each release built, scanned, approved and watched.
Describe a release in a sentence or paste a Jenkinsfile. The app writes the AWS
CloudFormation for that pipeline, then plays a run so you can see what stops it.

**Live demo: [codepipeline-change-gate.demo.tanglement.ai](https://codepipeline-change-gate.demo.tanglement.ai)**

All services and results are invented stand-ins, and nothing is deployed.

![A production release request read into pipeline settings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/codepipeline-change-gate/docs/main.webp)

## Try it

1. The page opens on a production release already built. Open **CloudFormation template** to read it.
2. Press **Shortcut attempt**. The request asks to skip approval and Checkmarx and to release all at once. The table still shows a required change and a canary, with a policy note for each.
3. Press **Ask the model to read it**. If a model answers, the service, environment, strategy and approval rows are each marked agrees, overruled or no answer.
4. Press **Run pipeline**. The run opens a change and waits. Press **Approve change** to watch traffic move, or **Reject change** to stop it.
5. Keeping the production request, choose **Drops test coverage** or **Adds a security finding** and run again: it stops before any change. Choose **Passes tests, errors in production**, approve, and the release rolls back. Then press **Ask the model what to do next**.

## What it does

| Part | What it does |
|---|---|
| The release request | Reads your text into settings and writes the template |
| Run it | Plays build, scans, change approval and traffic shift for the commit you pick |
| Checks on the system itself | Tries a Bitbucket webhook signature and scores the request reader on labelled examples |

## How the AI is kept honest

- **The model's reading is only compared.** Plain Java reads the request and writes the template. The model reads it too. Its reading is shown beside the code's. The limit is in the code's reading: it matches fixed words.
- **Production rules come back when a request drops them.** If the request has the plain word prod or production outside `//` and `#` lines (non-prod counts too), both scans and a change are added back, all at once becomes a canary, and the coverage floor is at least 80%.
- **A change is opened after the gates pass.** A failed SonarQube or Checkmarx stage stops the run before ServiceNow is asked. Outside production a request can switch the gates and the change off.
- **A completed decision is final.** A later approve or reject is refused. If a call to ServiceNow or Bitbucket fails during a decision, the run can be left half finished. There is no sign-in, and the answer is not read back from ServiceNow.
- **A model note is checked for numbers.** A wrong figure can still get through.

![A release rolled back after errors on the new version](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/codepipeline-change-gate/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[Spring Boot API]
  A --> S[Request reader and policy]
  S --> T[CloudFormation writer]
  A --> R[Run simulator]
  R --> C[ServiceNow and Bitbucket clients]
  C --> V[In-app stand-ins]
  A -->|optional| G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| App | Java 21, Spring Boot 3.3 |
| Page | One static HTML file |
| State | In memory |
| Output | CloudFormation for CodePipeline, CodeBuild and CodeDeploy on ECS |
| Tests | JUnit, and `cfn-lint` on sample templates in CI |

## Run it

Needs JDK 21 and Gradle. The page is then at http://localhost:8080.

```bash
cd projects/codepipeline-change-gate
gradle test bootJar
java -jar build/libs/app.jar
```

`LLM_GATEWAY_URL` turns the model on. Without it, the notes come from templates.

## Technical details

- **The template:** with its gates and approval on, a Bitbucket source through a CodeStar connection, a CodeBuild project that runs the scans, a manual approval that publishes to SNS and a Lambda, and a blue/green deployment with an alarm on a 5xx metric as a rollback trigger. Outside production a request can leave the scans and approval out.
- **The run:** scan results and error rates are fixed for each choice on the page. It rolls back above 1% errors. The template's alarm sets no load balancer, so do not count on it to fire.
- **Jenkinsfiles and comments:** lines that start with `//` or `#` are skipped. Other comments are read as part of the request.
- **Coverage:** the floor drives the simulated gate. In the template it is only a comment, so your SonarQube quality gate has to enforce it.
- **Not included:** the template has not been deployed to an AWS account. It expects an existing ECS cluster and service, listeners, target groups, artifact bucket, image repository and Bitbucket connection, plus `appspec.yaml`, `taskdef.json`, a Dockerfile and a Gradle wrapper with its JaCoCo and Sonar tasks. With approval on it also needs `ChangeLambdaBucket` and `ServiceNowSecretArn`. The Lambda's code is not included, and nothing installs the Checkmarx `cx` tool. Authentication for real accounts is not written.
- **Settings:** `SERVICENOW_URL`, `BITBUCKET_URL` and `BITBUCKET_WEBHOOK_SECRET` override defaults.
- **Limits:** a request longer than 4000 characters is refused (an emoji can count as two), and the newest 200 runs are kept.
