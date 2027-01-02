FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY src/ /app/src/
COPY plugin/lead-matching/includes/ /app/plugin/lead-matching/includes/
COPY data/results.json data/results-week2.json /app/data/
ENV PYTHONPATH=/app/src APP_ROOT=/app PORT=8080 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER app
EXPOSE 8080
CMD ["python", "-m", "callpage"]
