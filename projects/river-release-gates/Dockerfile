FROM python:3.11-slim-bookworm
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "packaging>=23"
# The two gate tools travel inside /app, so the demo also runs where only /app is taken over.
RUN pip install --no-cache-dir --target /app/vendor "ruff==0.17.8" "coverage==7.18.1" && rm -rf /app/vendor/bin/__pycache__
COPY src/ /app/src/
COPY sample/ /app/sample/
COPY infra/ /app/infra/
COPY reports/ /app/reports/
COPY pipelines/ /app/pipelines/
ENV PORT=8080
RUN useradd --create-home --uid 1001 app
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn gatedesk.app:app --app-dir src --host 0.0.0.0 --port ${PORT}"]
