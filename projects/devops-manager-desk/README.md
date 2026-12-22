# devops-manager-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://devops-manager-desk-demo.tanglement.dev

![manager desk screen](docs/screenshot.png)

A DevOps engineering manager has to keep production reliable and keep the team well. This desk shows who is being woken at night, which fixes promised after incidents are late, which services are not safe to run, and what to raise in each one-to-one. The people, services, incidents and costs are invented.

## Try it

1. Press **Reset data**. The first card reads **7 of 9** night pages on Sam Okafor, and a red line says Sam is primary again in weeks 1 and 3.
2. Set **Week 1** to *Mei Tanaka* and **Week 3** to *Jordan Ellis*. The red line becomes **Rotation has no warnings**. Then give *Alert on indexer queue age* an **Owner**: the second card drops to **0 with no owner**.
3. Open **Services and readiness** and press **Run readiness review**. session-gateway shows **8 blockers, 3 warnings**. Press **Assign to Sam** on any finding to make it a tracked action.
4. Press **Load a passing example**, then **Run readiness review** again. It reads **Ready for production**, and the third card drops from 3 to 2.
5. Open **Team and 1:1s**, press **Draft 1:1 notes with AI** (it can take half a minute), edit the text, and press **Save to 1:1 log**.

## Why it is built this way

- The readiness review parses the Kubernetes manifest and the Terraform and names the fix. A checklist ticked by hand says what someone believed, not what will deploy.
- Night pages, overdue actions, delivery figures and costs sit on one screen, because moving an on-call week or assigning a fix is a people decision and a reliability decision at once.
- Code writes the factual part of the one-to-one notes. A language model only suggests questions, and they are dropped if they contain a number that is not in the record or a verdict on the person. The screen says which version you are reading.
- Nothing rates or ranks an engineer. Pages and actions are prompts for a conversation, and the manager writes the conclusion.

## Technical details

- Python 3.11 and FastAPI (API docs at `/docs`). React 18 and TypeScript, built with Vite. One Docker image.
- Readiness checks: PyYAML for the manifest (replicas, pinned image, probes, resources, secrets in env, non-root, PodDisruptionBudget) and python-hcl2 for Terraform (RDS zones, backups, deletion protection, encryption, wildcard IAM actions, a CloudWatch alarm).
- Delivery figures (deploy frequency, lead time, change failure rate, time to restore) are computed from invented deploy records.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the questions are built from the record.
- Tests: pytest for the checks, the note guardrails and the API; Vitest for the small display helpers. Both run in CI.
- Not included: sign-in, a database (data is held in memory and resets on restart, and visitors share it), and live connections to AWS, a cluster or a pager. Nothing is applied anywhere.

```sh
docker build -t devops-manager-desk . && docker run -p 8080:8080 devops-manager-desk
```
