FROM ghcr.io/astral-sh/uv:0.8 AS uv

FROM python:3.11-slim
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml README.md ./
RUN uv pip install --system --no-cache -r pyproject.toml
COPY src/ /app/src/
RUN useradd --create-home --uid 1001 app
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn exportrecon.api:app --host 0.0.0.0 --port ${PORT}"]
