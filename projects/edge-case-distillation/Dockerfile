# The lines down to torch match the other torch demo, so a host stores that layer once.
FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.16.0 \
 && cd /usr/local/lib/python3.11/site-packages/torch && rm -rf test include lib/*.a
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "numpy>=1.26"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MALLOC_ARENA_MAX=2
RUN python -m edgedistill.pretrain
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn edgedistill.api:app --host 0.0.0.0 --port ${PORT}"]
