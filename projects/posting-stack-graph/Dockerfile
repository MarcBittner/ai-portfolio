FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json ./
RUN npm install --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.110" "uvicorn>=0.29"
COPY src/ /app/src/
COPY --from=web /web/dist/app.js /app/src/stackgraph/static/app.js
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1 DB_PATH=/app/stackgraph.db
RUN python -m stackgraph.data /app/stackgraph.db
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn stackgraph.api:app --host 0.0.0.0 --port ${PORT}"]
