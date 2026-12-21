# ci-tools: node
(cd cmd/workbench/web && npm install --no-audit --no-fund --no-package-lock && npm run build && npm run typecheck)
ci_default
