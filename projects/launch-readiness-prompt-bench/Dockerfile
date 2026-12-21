FROM node:20-slim AS web
WORKDIR /web
COPY web/package.json ./
RUN npm install --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
COPY --from=web /web/dist /app/src/promptbench/static
ENV PYTHONPATH=/app/src PORT=8080 LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai LLM_TIMEOUT=90
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn promptbench.api:app --host 0.0.0.0 --port ${PORT}"]
