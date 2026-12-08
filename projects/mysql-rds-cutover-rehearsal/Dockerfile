FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends mariadb-server && rm -rf /var/lib/apt/lists/* /var/lib/mysql
RUN useradd --create-home --uid 1001 app && install -d -o app -g app /data
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "pymysql>=1.1"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 DB_DIR=/data
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn rehearsal.api:app --host 0.0.0.0 --port ${PORT}"]
