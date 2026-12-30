FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY pyproject.toml README.md /app/
COPY src/ /app/src/
RUN pip install --no-cache-dir .
ENV PYTHONUNBUFFERED=1 PORT=8080
USER app
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request as u;u.urlopen('http://127.0.0.1:8080/health')"
CMD ["sh", "-c", "uvicorn schoolhours.api:app --host 0.0.0.0 --port ${PORT}"]
