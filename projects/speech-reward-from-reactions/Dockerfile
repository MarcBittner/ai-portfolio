FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu "torch>=2.4"
RUN pip install --no-cache-dir "numpy>=1.26" "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 MALLOC_ARENA_MAX=2 CORPUS=/app/corpus.pt
RUN python -m speechreward.prepare --out /app/corpus.pt
USER app
EXPOSE 8080
CMD ["python", "-m", "speechreward"]
