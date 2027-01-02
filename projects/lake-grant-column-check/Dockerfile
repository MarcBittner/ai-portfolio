FROM python:3.11-slim
WORKDIR /app
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER nobody
EXPOSE 8080
CMD ["python", "-m", "lakecheck"]
