FROM --platform=$BUILDPLATFORM node:22-alpine AS web
WORKDIR /w
COPY web/package.json ./
RUN npm install --no-audit --no-fund --no-package-lock
COPY web/ .
RUN npm run build

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
COPY --from=web /w/dist /app/static
ENV PYTHONPATH=/app/src PORT=8080 STATIC_DIR=/app/static
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn viewerlab.api:app --host 0.0.0.0 --port ${PORT}"]
