FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim AS filter
RUN pip install --no-cache-dir ziglang==0.15.1
COPY cpp/ /cpp/
RUN python /cpp/build.py wasm /filter.wasm

FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir fastapi uvicorn
COPY src/ /app/src/
COPY --from=web /web/dist/ /app/web/dist/
COPY --from=filter /filter.wasm /app/web/dist/filter.wasm
ENV PYTHONPATH=/app/src WEB_DIST=/app/web/dist PYTHONUNBUFFERED=1
USER nobody
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "gapfinder.main:app", "--host", "0.0.0.0", "--port", "8080"]
