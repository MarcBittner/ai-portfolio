FROM python:3.12-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-17 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.1,<5.3" "flask>=3.0,<4" "gunicorn>=22" "psycopg[binary]>=3.1"
COPY src/ /app/src/
COPY start.sh /app/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1 DJANGO_SETTINGS_MODULE=platform_core.settings
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
