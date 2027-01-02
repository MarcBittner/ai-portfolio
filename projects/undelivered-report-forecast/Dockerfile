FROM python:3.11-slim
WORKDIR /app
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PORT=8080
USER 1001
EXPOSE 8080
CMD ["python", "-m", "reportforecast.server"]
