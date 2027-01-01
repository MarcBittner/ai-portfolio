FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi==0.115.12" "uvicorn==0.34.2" "pydantic==2.11.4"
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
ENV PYTHONPATH=/app/src WEB_DIST=/app/web/dist
USER 1001
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "claimrescue.main:app", "--host", "0.0.0.0", "--port", "8080"]
