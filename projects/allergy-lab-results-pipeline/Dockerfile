FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "boto3>=1.34" "moto[dynamodb,s3,sqs]>=5.0"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn allergy_pipeline.api:app --host 0.0.0.0 --port ${PORT}"]
