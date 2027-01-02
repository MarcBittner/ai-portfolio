FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.9" "langgraph>=1.3,<1.4" "mcp>=2.4,<2.5" \
 && useradd --uid 1001 app
COPY src/ /app/src/
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080 LANGSMITH_TRACING=false PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
