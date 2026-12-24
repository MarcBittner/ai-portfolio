FROM node:20-bookworm-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim-bookworm AS py
WORKDIR /app
COPY src/ src/
COPY tasks/ tasks/

FROM golang:1.24-bookworm AS gobuild
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends python3 >/dev/null
COPY --from=py /app /app
WORKDIR /app
RUN PYTHONPATH=src python3 -m codeverify.build go

# gcc 14: older sanitizer runtimes fail to start on kernels with high address randomisation.
FROM gcc:14-bookworm AS cppbuild
COPY --from=py /app /app
WORKDIR /app
RUN PYTHONPATH=src python3 -m codeverify.build cpp

FROM py
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" && useradd --create-home --uid 1001 app
COPY --from=web /usr/local/bin/node /usr/local/bin/node
RUN PYTHONPATH=src python -m codeverify.build javascript && PYTHONPATH=src python -m codeverify.build python
COPY --from=gobuild /app/build/ build/
COPY --from=cppbuild /app/build/ build/
COPY --from=web /web/dist/ web/dist/
ENV PYTHONPATH=/app/src TASKS_DIR=/app/tasks BUILD_DIR=/app/build WEB_DIR=/app/web/dist PORT=8080 MALLOC_ARENA_MAX=2
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn codeverify.api:app --host 0.0.0.0 --port ${PORT}"]
