FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn dayonegate.api:app --host 0.0.0.0 --port ${PORT} --no-access-log"]
