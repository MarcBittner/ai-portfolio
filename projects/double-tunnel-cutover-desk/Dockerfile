FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "cryptography>=43" "fpdf2>=2.8"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1
USER 1001
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "twotunnel.main:app", "--host", "0.0.0.0", "--port", "8080"]
