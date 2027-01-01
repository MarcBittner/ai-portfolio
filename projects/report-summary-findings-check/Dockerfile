# No Node stage: static/ is the committed build of web/.
FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir fastapi==0.115.6 uvicorn==0.34.0
COPY src/ /app/src/
COPY static/ /app/static/
ENV PYTHONPATH=/app/src PORT=8080 WEB_DIST=/app/static PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["python", "-m", "summarycheck"]
