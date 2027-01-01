FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
# The first parse writes the grammar cache. Without it a cold start spends seconds on building the grammar.
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "pyyaml>=6.0" "python-hcl2>=8.0,<9" \
  && python -c "import hcl2; hcl2.loads('a = 1\n')"
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
ENV PYTHONPATH=/app/src WEB_DIST=/app/web/dist PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "bellgate.main:app", "--host", "0.0.0.0", "--port", "8080"]
