FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "duckdb>=1.4" "mcp>=1.30,<2" "jsonschema>=4.23" "starlette>=1.0" "uvicorn>=0.30"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
RUN useradd --uid 1001 app
USER app
EXPOSE 8080
CMD ["python", "-m", "nextstep"]
