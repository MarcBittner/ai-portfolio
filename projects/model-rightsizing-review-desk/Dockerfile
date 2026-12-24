FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "numpy>=1.26" "scipy>=1.12" "httpx>=0.27"
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
ENV PYTHONPATH=/app/src WEB_DIST=/app/web/dist PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "rightsizing.main:app", "--host", "0.0.0.0", "--port", "8080"]
