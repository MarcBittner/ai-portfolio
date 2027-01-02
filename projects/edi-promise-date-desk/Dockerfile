FROM python:3.11-slim
WORKDIR /app
COPY src/ /app/src/
COPY web/ /app/web/
COPY data/ /app/data/
ENV PYTHONPATH=/app/src APP_ROOT=/app PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER 1001
EXPOSE 8080
CMD ["python", "-m", "edidesk.server"]
