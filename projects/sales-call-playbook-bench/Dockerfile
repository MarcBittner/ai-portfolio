FROM node:22-slim AS web
WORKDIR /build
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY next.config.mjs tsconfig.json ./
COPY app/ app/
COPY lib/ lib/
RUN NEXT_TELEMETRY_DISABLED=1 npm run build

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30"
COPY src/ /app/src/
COPY --from=web /build/out /app/src/callbench/static
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn callbench.api:app --host 0.0.0.0 --port ${PORT}"]
