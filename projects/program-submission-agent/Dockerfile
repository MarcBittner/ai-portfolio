FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "httpx>=0.27"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080
RUN useradd --create-home --uid 1001 app
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn submission_agent.api:app --host 0.0.0.0 --port ${PORT}"]
