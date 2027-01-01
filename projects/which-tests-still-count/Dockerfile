FROM python:3.11-slim AS python
RUN pip install --no-cache-dir "fastapi==0.115.*" "uvicorn==0.30.*" "pyelftools==0.31"

# The only stage with a compiler: it builds each version, runs the tests and writes their records.
FROM python AS build
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev patch && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY src src
COPY firmware firmware
COPY data data
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
RUN python -m stillcounts.build --out /built

FROM build AS test
RUN pip install --no-cache-dir "pytest>=8" "ruff>=0.6" "httpx>=0.27"
COPY pyproject.toml ./
COPY tests tests
CMD ["sh", "-c", "ruff check --no-cache src tests && python -m pytest -q -p no:cacheprovider"]

FROM python
WORKDIR /app
COPY src src
COPY data data
COPY --from=build /built built
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 PORT=8080
USER 65534
EXPOSE 8080
HEALTHCHECK CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8080/health')"
CMD ["sh", "-c", "exec uvicorn --factory stillcounts.app:create_app --host 0.0.0.0 --port $PORT --no-access-log"]
