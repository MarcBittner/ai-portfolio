FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi==0.168.4" "uvicorn==0.58.0" "pydantic==2.14.4" "python-multipart==0.0.37" \
    "langgraph==1.3.6" "langgraph-checkpoint-sqlite==3.2.0" "mcp==2.4.1"
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
COPY start.sh /app/start.sh
# The MCP endpoint refuses any Host that is not local or listed here.
ENV PYTHONPATH=/app/src PORT=8080 WEB_DIST=/app/web/dist PUBLIC_HOSTS=support-answer-replay-demo.tanglement.dev
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
