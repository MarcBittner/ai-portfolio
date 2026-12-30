FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "uvicorn==0.58.0"
# Django travels inside /app so the app also runs on a shared host that has only uvicorn.
RUN pip install --no-cache-dir --no-compile --target /app/vendor "django>=5.1,<6" "djangorestframework>=3.15,<4" \
 && rm -rf /app/vendor/django/contrib/admin/static /app/vendor/django/contrib/gis \
 && find /app/vendor/django /app/vendor/rest_framework -type d -name LC_MESSAGES -prune -exec rm -rf {} +
COPY src/ /app/src/
ENV PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn screendesk.asgi:app --app-dir /app/src --host 0.0.0.0 --port ${PORT}"]
