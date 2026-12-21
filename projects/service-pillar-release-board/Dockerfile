FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.0,<5.2" "gunicorn>=22"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src DJANGO_SETTINGS_MODULE=pillarboard.settings PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "python -m django migrate --noinput && python -m pillarboard.seed && exec gunicorn pillarboard.wsgi --bind 0.0.0.0:${PORT} --workers 1 --threads 4"]
