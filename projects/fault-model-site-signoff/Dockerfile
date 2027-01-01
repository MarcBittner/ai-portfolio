FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir fastapi==0.170.9 uvicorn==0.58.0 pydantic==2.14.4 httpx==0.29.0 \
    numpy==2.4.6 pandas==3.1.2 scikit-learn==1.9.1
COPY src/ /app/src/
COPY --from=web /web/dist/web/browser /app/web
ENV PYTHONPATH=/app/src WEB_DIST=/app/web PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
    MALLOC_ARENA_MAX=1 MALLOC_TRIM_THRESHOLD_=131072
USER nobody
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "signoff.main:app", "--host", "0.0.0.0", "--port", "8080"]
