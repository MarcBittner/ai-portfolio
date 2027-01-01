FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim AS base
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng && rm -rf /var/lib/apt/lists/*
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "pypdfium2>=4.30" "pillow>=10"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 WEB_DIST=/app/web/dist OMP_THREAD_LIMIT=1 MALLOC_ARENA_MAX=2

# The OCR tests need Tesseract, so CI runs them here (ci.sh).
FROM base AS test
RUN pip install --no-cache-dir "pytest>=8" "httpx>=0.27"
COPY pyproject.toml ./
COPY tests/ /app/tests/
CMD ["pytest", "-q", "-p", "no:cacheprovider"]

FROM base
RUN useradd --create-home --uid 1001 app
COPY --from=web /web/dist /app/web/dist
USER app
EXPOSE 8080
CMD ["python", "-m", "claimtrace"]
