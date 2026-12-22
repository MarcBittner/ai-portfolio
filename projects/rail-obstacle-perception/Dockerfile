FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "numpy>=1.26" "onnxruntime>=1.18" "pillow>=10" "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 OMP_NUM_THREADS=1
USER app
EXPOSE 8080
CMD ["python", "-m", "railperc"]
