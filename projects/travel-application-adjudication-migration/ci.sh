ci_service postgres postgres:16
export DATABASE_URL="postgresql${DATABASE_URL#postgres}"
ci_python dev,postgres
