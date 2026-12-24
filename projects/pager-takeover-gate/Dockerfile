FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 WEB_DIST=/app/web/dist
USER nobody
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "pagergate.main:app", "--host", "0.0.0.0", "--port", "8080"]
