FROM python:3.11-slim
WORKDIR /app
COPY src/ /app/src/
COPY data/ /app/data/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PORT=8080
USER nobody
EXPOSE 8080
CMD ["python", "-m", "cutoff"]
