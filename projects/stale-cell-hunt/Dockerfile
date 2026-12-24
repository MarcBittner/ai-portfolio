FROM node:22-slim AS web
WORKDIR /build/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npx vite build

FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30"
COPY src/ /app/src/
COPY --from=web /build/src/stalecell/static/ /app/src/stalecell/static/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
USER nobody
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "stalecell.main:app", "--host", "0.0.0.0", "--port", "8080"]
