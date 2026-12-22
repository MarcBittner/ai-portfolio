FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "numpy>=1.26"
COPY src ./src
COPY --from=web /web/dist ./web/dist
ENV PYTHONPATH=/app/src PORT=8080 OPENBLAS_NUM_THREADS=1
USER nobody
CMD ["sh", "-c", "exec uvicorn hoa.app:app --host 0.0.0.0 --port ${PORT}"]
