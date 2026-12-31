FROM python:3.11-slim AS worn
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev && rm -rf /var/lib/apt/lists/*
COPY src/wipecheck/worn.c /worn.c
RUN cc -shared -fPIC -O2 -o /worn.so /worn.c

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30"
COPY src/ /app/src/
COPY --from=worn /worn.so /app/worn.so
ENV PYTHONPATH=/app/src PORT=8080 WORN_LIB=/app/worn.so
USER app
EXPOSE 8080
CMD ["python", "-m", "wipecheck"]
