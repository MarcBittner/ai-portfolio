FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "flask>=3.0" "sqlalchemy>=2.0" "graphql-core>=3.2" "gunicorn>=22"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src \
    PORT=8080 \
    TURNOVER_DB=sqlite:////tmp/turnover.db
USER app
EXPOSE 8080
CMD ["sh", "-c", "gunicorn -w 1 --threads 4 -b 0.0.0.0:${PORT} 'turnover_api.app:create_app()'"]
