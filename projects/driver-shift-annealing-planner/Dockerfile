FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "numpy>=1.26" "scipy>=1.11" \
    "dimod>=0.12" "dwave-samplers>=1.2" "minorminer>=0.2.13" "dwave-graphs>=1.3"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn shiftplan.app:app --host 0.0.0.0 --port ${PORT:-8080}"]
