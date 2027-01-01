FROM prom/prometheus:v3.5.0 AS prometheus

FROM python:3.11-slim
COPY --from=prometheus /bin/prometheus /usr/local/bin/prometheus
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "ansible-core>=2.18,<2.19" "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
RUN python -m compileall -q /app/src
COPY start.sh /app/start.sh
# Two malloc arenas are plenty here and keep the threaded processes small.
ENV PYTHONPATH=/app/src PORT=8080 MALLOC_ARENA_MAX=2
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
