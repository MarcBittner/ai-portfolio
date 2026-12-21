FROM python:3.12-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.0,<6" "gunicorn>=22"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 DJANGO_SETTINGS_MODULE=desk.settings DB_PATH=/tmp/desk.sqlite3
USER app
EXPOSE 8080
CMD ["sh", "-c", "gunicorn desk.wsgi --bind 0.0.0.0:${PORT} --workers 1 --threads 4 --timeout 60"]
