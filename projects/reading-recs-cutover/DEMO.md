JD stack: Python (FastAPI, Django), Go and gRPC, PostgreSQL, BigQuery, Spark, Databricks, AWS SageMaker, Vertex AI, Weaviate, Kubernetes.
Demo stack: Python, FastAPI, a REST API, a two-stage recommender with a logistic ranker written in plain Python, plain HTML and JavaScript, Docker.
JD problem: Move a reading app's collaborative-filtering recommender to a retrieval and ranking stack with real-time and social signals while the old one keeps running.
Demo addresses: Runs both side by side on made-up readers, gates traffic per reader group, rolls back on a serving fault and reads an A/B test. https://reading-recs-cutover-demo.tanglement.dev
