FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir .
ENV PORT=8080 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
EXPOSE 8080
USER nobody
CMD ["sh", "-c", "uvicorn roadgate.app:app --host 0.0.0.0 --port ${PORT}"]
