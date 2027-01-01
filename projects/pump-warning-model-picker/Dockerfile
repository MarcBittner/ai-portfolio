FROM python:3.11-slim-bookworm
WORKDIR /app
COPY pyproject.toml ./
COPY src/ src/
RUN pip install --no-cache-dir . && useradd --create-home --uid 1001 app
# One thread, so that answer times are those of one reading on one core.
ENV PORT=8080 ARTIFACTS=/app/artifacts OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
RUN python -m pumppick.train /app/artifacts
USER app
EXPOSE 8080
CMD ["python", "-m", "pumppick"]
