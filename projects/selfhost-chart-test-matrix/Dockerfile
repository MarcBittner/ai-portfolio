FROM alpine/helm:3.16.2 AS helm

FROM python:3.11-slim
COPY --from=helm /usr/bin/helm /usr/local/bin/helm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "pyyaml>=6"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 HOME=/tmp
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn chartmatrix.api:app --host 0.0.0.0 --port ${PORT}"]
