# ci-tools: node
ci_ruby "bin/rails test"
(cd web && ci_node)
