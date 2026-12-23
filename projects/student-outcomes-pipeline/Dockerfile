FROM python:3.11-slim-bookworm AS models
WORKDIR /app
RUN pip install --no-cache-dir "dbt-core>=1.9" "dbt-duckdb>=1.9"
COPY dbt/ ./dbt/
RUN dbt compile --project-dir dbt --profiles-dir dbt

FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "duckdb>=1.1" "pandas>=2.2" "streamlit>=1.50"
COPY src/ ./src/
COPY .streamlit/ ./.streamlit/
COPY --from=models /app/dbt/target/manifest.json ./dbt/target/manifest.json
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec streamlit run src/outcomes/app.py --server.port=$PORT --server.address=0.0.0.0"]
