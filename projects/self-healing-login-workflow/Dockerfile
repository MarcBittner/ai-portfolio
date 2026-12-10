FROM python:3.11-slim
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-pw
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "playwright==1.55.0" \
 && playwright install --with-deps --only-shell chromium && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 HOME=/tmp
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn healer.api:app --host 0.0.0.0 --port ${PORT}"]
