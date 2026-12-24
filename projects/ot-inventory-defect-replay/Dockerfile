FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM golang:1.22-bookworm AS consumer
WORKDIR /src
COPY go.mod main.go ./
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /consumer .

FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
COPY --from=consumer /consumer /app/consumer
ENV PYTHONPATH=/app/src PORT=8080 WEB_DIST=/app/web/dist REPLAY_BIN=/app/consumer
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn otreplay.app:app --host 0.0.0.0 --port ${PORT}"]
