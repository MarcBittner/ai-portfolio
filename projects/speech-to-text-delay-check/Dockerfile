# Only the recorded measurements and ten short sound files are served: no model, no ONNX Runtime.
FROM python:3.11-slim
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30"
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY src/ /app/src/
COPY web/ /app/web/
COPY results/ /app/results/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["python", "-m", "sttdelay"]
