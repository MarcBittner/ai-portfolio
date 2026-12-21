ci_service mongo
export MONGODB_TEST_URI="mongodb://127.0.0.1:$CI_PORT"
ci_default
