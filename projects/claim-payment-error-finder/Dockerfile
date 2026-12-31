FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "numpy>=1.26" "scikit-learn>=1.5"
RUN pip install --no-cache-dir "joblib>=1.3"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 DATA_DIR=/app/data OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
# The data and model are built into the image so a small instance starts at once.
RUN python -m payerrors.build
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn payerrors.api:app --host 0.0.0.0 --port ${PORT}"]
