ci_service postgres
export DATABASE_URL="${DATABASE_URL%/app}/charter_test"
ci_ruby "bin/rails db:create db:schema:load && bin/rails test"
cd web && ci_node && cd ..
