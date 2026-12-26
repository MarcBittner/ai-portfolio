FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
ENV PYTHONPATH=/app/src PORT=8080 WEB_DIST=/app/web/dist TMPDIR=/home/app
USER app
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "denialplanner.api:app", "--host", "0.0.0.0", "--port", "8080"]
