FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "mcp>=1.30,<2" "fastapi>=0.115" "uvicorn>=0.30" "jsonschema>=4.23"
COPY src/ /app/src/
COPY data/ /app/data/
COPY actions/ /app/actions/
COPY docs/ /app/docs/
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn routedesk.api:app --host 0.0.0.0 --port ${PORT}"]
