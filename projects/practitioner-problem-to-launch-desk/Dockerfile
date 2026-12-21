FROM python:3.12-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.0,<5.3" "djangorestframework>=3.15" "gunicorn>=22"
COPY desk/ /app/desk/
COPY core/ /app/core/
COPY manage.py /app/
RUN mkdir /app/data && chown app /app/data
ENV PORT=8080 DESK_DB=/app/data/desk.sqlite3 PYTHONUNBUFFERED=1
USER app
EXPOSE 8080
CMD ["sh", "-c", "python manage.py migrate --run-syncdb -v0 && gunicorn desk.wsgi --bind 0.0.0.0:${PORT} --workers 1 --threads 4 --timeout 120"]
