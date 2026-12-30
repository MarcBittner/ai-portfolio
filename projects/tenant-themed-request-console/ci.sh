# ci-tools: node
ci_default
(cd web && npm ci --no-audit --no-fund && npm run typecheck && npm test && npm run build)
