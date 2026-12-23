FROM python:3.12-slim-bookworm AS train
WORKDIR /app
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir ".[train]" && python -m docqa.build /artifacts

FROM python:3.12-slim-bookworm
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd --create-home --uid 1001 app
COPY --from=train /artifacts ./artifacts
ENV DOCQA_ARTIFACTS=/app/artifacts PORT=8080 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MALLOC_ARENA_MAX=2
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn docqa.api:app --host 0.0.0.0 --port ${PORT}"]
