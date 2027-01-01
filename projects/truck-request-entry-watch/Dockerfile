FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src/ src/
RUN pip install --no-cache-dir --disable-pip-version-check . && rm -rf build src/*.egg-info \
    && useradd --create-home --uid 1001 app
ENV PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER app
EXPOSE 8080
CMD ["python", "-m", "truckentry"]
