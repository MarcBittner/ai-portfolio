FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.2,<6" "waitress>=3.0" && useradd --uid 1001 app
COPY src/ ./src/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["python", "-m", "syncdesk"]
