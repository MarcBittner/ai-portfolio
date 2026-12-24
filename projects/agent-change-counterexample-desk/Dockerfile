FROM composer:2 AS php
WORKDIR /php
COPY php/composer.json php/composer.lock ./
RUN composer install --no-dev --no-interaction --prefer-dist --ignore-platform-reqs --no-autoloader

FROM node:22-slim AS web
WORKDIR /build/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY php/src/ ../php/src/
COPY php/samples/ ../php/samples/
COPY --from=php /php/vendor/webonyx/ ../php/vendor/webonyx/
COPY web/ ./
RUN npm run build && node scripts/pack.mjs out

FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "httpx>=0.27"
COPY src/ /app/src/
COPY --from=web /build/web/out/ /app/web/out/
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1
USER nobody
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "changedesk.main:app", "--host", "0.0.0.0", "--port", "8080"]
