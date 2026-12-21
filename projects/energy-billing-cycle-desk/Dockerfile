FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.0,<5.3" "djangorestframework>=3.15" "celery>=5.4" "gunicorn>=22"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 DJANGO_SETTINGS_MODULE=cycle_desk.settings PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["sh", "-c", "django-admin migrate --run-syncdb -v0 && django-admin seed_demo && exec gunicorn cycle_desk.wsgi --bind 0.0.0.0:${PORT} --workers 1 --threads 4"]
