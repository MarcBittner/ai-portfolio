FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY pyproject.toml ./
COPY src/ src/
RUN pip install --no-cache-dir .
ENV PORT=8080 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn photograde.app:app --host 0.0.0.0 --port ${PORT:-8080}"]
