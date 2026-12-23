FROM gcr.io/cloud-spanner-emulator/emulator:1.5.45 AS spanner
FROM gcr.io/google.com/cloudsdktool/google-cloud-cli:emulators AS gcloud

FROM python:3.11-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends openjdk-21-jre-headless && rm -rf /var/lib/apt/lists/*
COPY --from=spanner /gateway_main /emulator_main /opt/spanner/
COPY --from=gcloud /google-cloud-sdk/platform/pubsub-emulator/lib/ /opt/pubsub/
WORKDIR /app
COPY pyproject.toml ./
COPY src/ ./src/
RUN pip install --no-cache-dir .
COPY start.sh ./
ENV PORT=8080 BACKEND=gcp SPANNER_EMULATOR_HOST=127.0.0.1:9010 PUBSUB_EMULATOR_HOST=127.0.0.1:8085
RUN useradd --create-home --uid 1001 app
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
