FROM python:3.11-slim-bookworm
WORKDIR /app
RUN pip install --no-cache-dir --only-binary=:all: "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "clingo>=5.7" "z3-solver>=4.13"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080
RUN useradd --create-home --uid 1001 app
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn lotreason.api:app --host 0.0.0.0 --port ${PORT}"]
