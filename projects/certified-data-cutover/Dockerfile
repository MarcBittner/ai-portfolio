FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir .
RUN useradd --create-home --uid 1001 app
USER app
ENV PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "uvicorn cutover.api:app --host 0.0.0.0 --port ${PORT}"]
