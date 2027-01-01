FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends openssl ca-certificates && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "cryptography>=42"
COPY src/ /app/src/
# The sample certificates are made here; their private keys are deleted with the temporary folder.
RUN PYTHONPATH=/app/src python -m certrepair.make_sets /app/sets
ENV PYTHONPATH=/app/src PORT=8080 CERT_SETS=/app/sets
USER app
EXPOSE 8080
CMD ["python", "-m", "certrepair"]
