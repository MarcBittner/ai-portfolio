FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "duckdb>=1.1" "fastapi>=0.115" "pyyaml>=6" "uvicorn>=0.30"
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
ENV PYTHONPATH=/app/src WEB_DIST=/app/web/dist PYTHONDONTWRITEBYTECODE=1 HOME=/tmp
USER 1001
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "noticing.main:app", "--host", "0.0.0.0", "--port", "8080"]
