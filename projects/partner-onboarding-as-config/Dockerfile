FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.0,<6" "pyyaml>=6" "gunicorn>=22"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["sh", "-c", "gunicorn partnercfg.wsgi --bind 0.0.0.0:${PORT} --workers 1 --threads 8 --timeout 120 --worker-tmp-dir /tmp"]
