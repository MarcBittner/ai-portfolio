FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 FIGURES_DB=/app/figures.db
# The made-up events go through the intake here, once. The image keeps the daily totals.
RUN python -m releaseguard.seed
USER app
EXPOSE 8080
CMD ["python", "-m", "releaseguard"]
