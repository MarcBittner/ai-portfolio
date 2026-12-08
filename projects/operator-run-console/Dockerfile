FROM node:20-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn[standard]>=0.30" "websockets>=12"
COPY src/ /app/src/
COPY --from=web /web/dist /app/static
ENV PYTHONPATH=/app/src PORT=8080 STATIC_DIR=/app/static
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn operator_run.api:app --host 0.0.0.0 --port ${PORT}"]
