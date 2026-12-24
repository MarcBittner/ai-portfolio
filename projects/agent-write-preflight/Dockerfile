FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY pyproject.toml ./
COPY src/ ./src/
RUN pip install --no-cache-dir .
COPY --from=web /web/dist /app/web/dist
ENV PORT=8080 WEB_DIST=/app/web/dist PYTHONUNBUFFERED=1
USER app
EXPOSE 8080
CMD ["python", "-m", "preflight"]
