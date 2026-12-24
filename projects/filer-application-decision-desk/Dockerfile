FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "PyJWT>=2.9" "pyyaml>=6.0"
COPY infra/ /app/infra/
COPY src/ /app/src/
RUN useradd --uid 1001 --no-create-home app
USER app
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "filerdesk.main:app", "--host", "0.0.0.0", "--port", "8080"]
