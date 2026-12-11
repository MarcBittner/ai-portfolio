FROM node:20-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json* ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm test && npm run build

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "pymongo>=4.7" "mongomock>=4.1"
COPY src/ /app/src/
COPY --from=web /web/build /app/web/build
ENV PYTHONPATH=/app/src \
    STATIC_DIR=/app/web/build \
    PORT=8080
USER app
EXPOSE 8080
HEALTHCHECK CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/health')"
CMD ["sh", "-c", "uvicorn rtarena.api:app --host 0.0.0.0 --port ${PORT}"]
