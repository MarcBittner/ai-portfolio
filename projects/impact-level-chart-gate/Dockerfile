FROM python:3.11-slim-bookworm AS helm
COPY get-helm.sh /get-helm.sh
RUN sh /get-helm.sh /out

FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "pyyaml>=6"
COPY --from=helm /out/helm /usr/local/bin/helm
COPY src/ /app/src/
COPY charts/ /app/charts/
ENV PYTHONPATH=/app/src CHARTS_DIR=/app/charts HOME=/tmp PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn chartgate.app:app --host 0.0.0.0 --port ${PORT:-8080}"]
