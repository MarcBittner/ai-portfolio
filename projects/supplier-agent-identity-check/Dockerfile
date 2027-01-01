FROM python:3.11-slim
# Unbound is the validating resolver that does check 1.
RUN apt-get update && apt-get install -y --no-install-recommends unbound && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "dnspython>=2.7,<3" "cryptography>=43" "a2a-sdk>=1.0,<2" "mcp>=2,<3" \
    "fastapi>=0.115" "uvicorn>=0.30"
COPY src/ /app/src/
COPY data/ /app/data/
ENV PYTHONPATH=/app/src PORT=8080 MALLOC_ARENA_MAX=2 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["python", "-m", "agentcheck"]
