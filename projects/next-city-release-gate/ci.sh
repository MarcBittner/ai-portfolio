# The search needs pgvector, which the plain PostgreSQL image does not carry.
ci_service postgres pgvector/pgvector:pg17
ci_python
