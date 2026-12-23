FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pandas>=2.2,<3" "pyarrow>=15" tzdata
COPY src/ /app/src/
COPY web/ /app/web/
ENV PYTHONPATH=/app/src PORT=8080 WEB_DIR=/app/web
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn roadfeed.api:app --host 0.0.0.0 --port ${PORT}"]
