# ci-tools: node java
(cd web && npm ci && npm run typecheck && npm test && npm run build)
ci_gradle
