FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "numpy>=1.26" "scikit-learn>=1.5" "lightgbm>=4.3"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 OMP_NUM_THREADS=1
# trained at image build so a small free instance only loads the result
RUN python -m pd_review.build
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn pd_review.api:app --host 0.0.0.0 --port ${PORT}"]
