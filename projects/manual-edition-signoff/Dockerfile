FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 STATE_DIR=/app/state MALLOC_ARENA_MAX=1 MALLOC_TRIM_THRESHOLD_=65536 MALLOC_MMAP_THRESHOLD_=65536 PORT=8080
COPY pyproject.toml ./
COPY src ./src
# The package is installed, then the starting registry is built by real runs, so a start costs no build.
RUN pip install --no-cache-dir . && rm -rf build src/*.egg-info && \
    find /usr/local/lib/python3.11/site-packages/pandas /usr/local/lib/python3.11/site-packages/numpy \
         -type d -name tests -prune -exec rm -rf {} + && \
    python -m signoff seed && touch state/seeded && mv state seed && \
    useradd -r -u 1001 app && chown app /app
COPY start.sh ./
USER app
EXPOSE 8080
CMD ["sh", "start.sh"]
