FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "mcp>=1.12,<2" "fastapi>=0.115" "uvicorn>=0.30" \
    "pydantic>=2.7" "jsonschema>=4"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn mcp_workflow_builder.api:app --host 0.0.0.0 --port ${PORT}"]
