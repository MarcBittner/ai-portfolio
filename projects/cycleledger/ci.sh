ci_service postgres postgres:16
export DATABASE_URL="${DATABASE_URL%/app}/cycleledger_test"
ci_ruby "bin/rails db:prepare; bin/rails test"
