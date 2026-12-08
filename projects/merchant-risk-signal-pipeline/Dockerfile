FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "django>=5.0" "gunicorn>=22"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec gunicorn riskpipe.site:application --bind 0.0.0.0:${PORT} --workers 1 --threads 6 --timeout 120"]
