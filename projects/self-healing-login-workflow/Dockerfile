FROM python:3.11-slim
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-pw
# Only the libraries headless shell links; `install --with-deps` adds a desktop's worth more.
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 libnss3 libnspr4 libatk1.0-0t64 \
    libatk-bridge2.0-0t64 libdbus-1-3 libcups2t64 libxkbcommon0 libatspi2.0-0t64 libxcomposite1 libxdamage1 libxfixes3 \
    libxrandr2 libgbm1 libcairo2 libpango-1.0-0 libasound2t64 fonts-liberation && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "playwright==1.55.0" \
 && playwright install --only-shell chromium
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 HOME=/tmp
USER app
EXPOSE 8080
CMD ["sh", "-c", "uvicorn healer.api:app --host 0.0.0.0 --port ${PORT}"]
