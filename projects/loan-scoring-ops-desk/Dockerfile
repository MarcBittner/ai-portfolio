FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "numpy>=1.26" "scikit-learn>=1.4"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 OMP_NUM_THREADS=1
RUN useradd --uid 1001 app
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn loanops.app:app --host 0.0.0.0 --port ${PORT}"]
