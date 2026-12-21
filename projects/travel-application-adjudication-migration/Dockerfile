FROM python:3.12-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.1,<5.3" "gunicorn>=22"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1 DJANGO_SETTINGS_MODULE=travel_adjudication.settings
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec gunicorn travel_adjudication.wsgi:application --bind 0.0.0.0:${PORT} --workers 1 --threads 4"]
