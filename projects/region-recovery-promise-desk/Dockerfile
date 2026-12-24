FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "python-hcl2>=7,<8" "pyyaml>=6"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
USER nobody
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "promisedesk.main:app", "--host", "0.0.0.0", "--port", "8080"]
