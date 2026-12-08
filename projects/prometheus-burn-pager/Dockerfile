FROM prom/prometheus:v2.55.1 AS prom

FROM python:3.11-slim AS tsdb
COPY --from=prom /bin/prometheus /bin/promtool /usr/local/bin/
COPY src/ /app/src/
RUN cd /app/src && python -m burnpager.sim /tmp/samples.om && python -m burnpager.slo > /tmp/rules.yaml \
 && promtool check rules /tmp/rules.yaml \
 && promtool tsdb create-blocks-from openmetrics /tmp/samples.om /opt/tsdb >/dev/null

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY --from=prom /bin/prometheus /usr/local/bin/
COPY --from=tsdb /opt/tsdb /opt/tsdb
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 TSDB_SEED=/opt/tsdb GOMEMLIMIT=96MiB
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn burnpager.api:app --host 0.0.0.0 --port ${PORT}"]
