FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tsconfig.json rollup.config.js ./
COPY core/ core/
COPY web/ web/
COPY force-app/ force-app/
COPY org/ org/
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "httpx>=0.27"
COPY src/ /app/src/
COPY --from=web /web/dist /app/dist
ENV PYTHONPATH=/app/src WEB_DIST=/app/dist PYTHONDONTWRITEBYTECODE=1
USER 1001
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "actioncheck.main:app", "--host", "0.0.0.0", "--port", "8080"]
