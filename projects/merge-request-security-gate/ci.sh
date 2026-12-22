ci_service postgres
ci_ruby "bin/rails test"
cd web && ci_node
cd ..
