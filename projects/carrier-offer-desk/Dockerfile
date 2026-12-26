FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "httpx>=0.27" "numpy>=2.0"
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 WEB_DIST=/app/web/dist OPENBLAS_NUM_THREADS=1
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "offerdesk.main:app", "--host", "0.0.0.0", "--port", "8080"]
