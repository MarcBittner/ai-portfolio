FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run typecheck && npm run test && npm run build

FROM python:3.11-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 1001 app \
 && mkdir -p /data /app \
 && chown app /data /app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.1,<5.3" "djangorestframework>=3.15" "gunicorn>=22" "psycopg[binary]>=3.2" "pytest>=8" "pytest-django>=4.8" "ruff>=0.6"
COPY pyproject.toml README.md ./
COPY src/ /app/src/
COPY services/ /app/services/
COPY tests/ /app/tests/
COPY deploy/ /app/deploy/
COPY docs/ /app/docs/
COPY --from=web /web/dist /app/web/dist
RUN ruff check src tests services \
 && PYTHONPATH=/app/src:/app/services python -m pytest -q -p no:cacheprovider --junitxml=/tmp/junit.xml \
 && python /app/deploy/build_info.py /tmp/junit.xml /app/build-info.json \
 && rm -rf /app/tests /tmp/junit.xml /tmp/legalplan.sqlite3* /app/.pytest_cache /app/.ruff_cache \
 && python -m pip uninstall -y pytest pytest-django ruff >/dev/null 2>&1 || true
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PORT=8080 WEB_DIST=/app/web/dist
USER app
EXPOSE 8080
HEALTHCHECK --start-period=90s CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8080')+'/health', timeout=3)"
CMD ["/app/deploy/start.sh"]
