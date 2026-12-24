FROM python:3.11-slim-bookworm
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY pyproject.toml ./
COPY src/ ./src/
RUN pip install --no-cache-dir .
COPY start.sh ./
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
