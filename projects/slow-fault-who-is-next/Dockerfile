FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
# numpy and scipy ship their test suites; without them the image is much smaller.
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "numpy>=1.26" "scipy>=1.11" \
    && find /usr/local/lib/python3.11/site-packages -type d -name tests -prune -exec rm -rf {} +
COPY src/ /app/src/
RUN python -m compileall -q /app/src
ENV PYTHONPATH=/app/src PORT=8080 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
USER app
EXPOSE 8080
CMD ["python", "-m", "slowfault"]
