FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "websockets>=13" "pydantic>=2.7" "numpy>=2.0"
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080 WEB_DIST=/app/web/dist OPENBLAS_NUM_THREADS=1
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
