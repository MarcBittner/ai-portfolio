# ci-tools: node
ci_service postgres
export DATABASE_URL="${DATABASE_URL%/app}/desk_test"
ci_ruby "bin/rails db:create db:schema:load; bundle exec rspec"
(cd web && ci_node)
