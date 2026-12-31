FROM python:3.11-slim AS git
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*

# Only the git program is carried over: it unpacks the shop's history and applies the changes.
FROM python:3.11-slim
COPY --from=git /usr/bin/git /usr/bin/git
RUN ln -s git /usr/bin/git-upload-pack
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "pytest>=8"
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY src/ /app/src/
COPY history/ /app/history/
COPY changes/ /app/changes/
COPY start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
