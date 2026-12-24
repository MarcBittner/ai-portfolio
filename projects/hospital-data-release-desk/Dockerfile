FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi==0.115.14" "uvicorn==0.34.3" "pydantic==2.11.7" "duckdb==1.3.2" "python-hcl2==8.3.0" "pyyaml==6.0.2"
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
ENV PYTHONPATH=/app/src WEB_DIST=/app/web/dist PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "releasedesk.main:app", "--host", "0.0.0.0", "--port", "8080"]
