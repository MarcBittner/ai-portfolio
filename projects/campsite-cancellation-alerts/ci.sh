# ci-tools: node
ci_default

# The React Native app must bundle for both phone platforms.
(cd mobile && npm ci --no-audit --no-fund && npm run typecheck && npm run bundle)
