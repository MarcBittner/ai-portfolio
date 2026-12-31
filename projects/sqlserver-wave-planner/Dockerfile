FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" \
 && pip install --no-cache-dir --no-deps --target /app/vendor "sqlglot==30.41.0"
COPY src/waveplan/ /app/waveplan/
ENV PYTHONDONTWRITEBYTECODE=1
USER 1001
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "waveplan.main:app", "--host", "0.0.0.0", "--port", "8080"]
