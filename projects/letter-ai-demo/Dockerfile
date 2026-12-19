FROM python:3.12-slim AS backend
WORKDIR /b
COPY pyproject.toml README.md ./
COPY src/ src/
COPY tests/ tests/
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "httpx>=0.27" "pytest>=8" \
 && PYTHONPATH=src python -m pytest -q -p no:cacheprovider | tee /tmp/pytest.txt \
 && sed -n 's/^\([0-9]*\) passed.*/\1/p' /tmp/pytest.txt > /tmp/backend-tests.txt

FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
COPY --from=backend /tmp/backend-tests.txt ./backend-tests.txt
RUN npm run lint && npm test && npm run build

FROM python:3.12-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PORT=8080 WEB_DIST=/app/web/dist
USER app
EXPOSE 8080
HEALTHCHECK --start-period=15s CMD python -c "import urllib.request,os,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT','8080'), timeout=3).status == 200 else 1)"
CMD ["sh", "-c", "exec uvicorn revfloor.api:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers"]
