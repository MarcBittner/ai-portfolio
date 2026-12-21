# Release pipeline (how this service ships to AWS)

1. Pull request: typecheck, unit and API tests (`npm run typecheck && npm test`), web bundle build.
2. Merge to main: build the image once, tag it with the git sha, push it to ECR.
3. Deploy: `aws cloudformation deploy --template-file deploy/aws/template.yaml --parameter-overrides Image=<ecr>:<sha> GitSha=<sha> ...`.
   ECS replaces tasks with 100% minimum healthy and a deployment circuit breaker that rolls back when the new tasks fail `/ready`.
4. Verify: the load balancer probes `/health`; the Operations tab shows build sha, migration state and route latency; request logs are one JSON line each, ready for CloudWatch Logs Insights.
5. Roll back: redeploy the previous sha. Migrations are additive and numbered (`src/db.ts`), so the previous image runs against the newer schema.

Incident first steps: check `/ready`, then the `5xx` and `p95_ms` rows on the Operations tab, then the audit trail for the last change to the affected site.
