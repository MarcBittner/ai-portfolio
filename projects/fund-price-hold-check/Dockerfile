FROM python:3.11-slim
WORKDIR /app
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --uid 1001 app
USER app
EXPOSE 8080
CMD ["python", "-m", "pricecheck"]
