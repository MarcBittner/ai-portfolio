FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "PyYAML>=6.0" "python-hcl2>=7.3,<8" \
  && useradd --uid 1001 app
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
USER 1001
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "carryover.main:app", "--host", "0.0.0.0", "--port", "8080"]
