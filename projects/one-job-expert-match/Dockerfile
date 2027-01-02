# The page is built beforehand and committed (web/dist), so nothing is built or fetched at start.
FROM python:3.11-slim
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" && useradd --create-home --uid 1001 app
WORKDIR /app
COPY src/ src/
COPY data/ data/
COPY web/dist/ web/dist/
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec python -m uvicorn onejob.app:app --app-dir src --host 0.0.0.0 --port ${PORT:-8080}"]
