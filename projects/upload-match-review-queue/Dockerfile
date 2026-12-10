FROM node:22-slim AS web
WORKDIR /w/web
RUN npm install -g typescript@5.6.3
COPY web/ ./
RUN tsc -p tsconfig.json

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
COPY --from=web /w/src/reviewqueue/static/app.js /app/src/reviewqueue/static/app.js
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn reviewqueue.api:app --host 0.0.0.0 --port ${PORT}"]
