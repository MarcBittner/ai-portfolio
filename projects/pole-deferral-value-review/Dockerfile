FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ /app/src/
COPY data/ /app/data/
COPY --from=web /web/dist /app/web/dist
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 MALLOC_ARENA_MAX=2 PORT=8080 WEB_DIST=/app/web/dist
USER app
EXPOSE 8080
CMD ["python", "-m", "polereview"]
