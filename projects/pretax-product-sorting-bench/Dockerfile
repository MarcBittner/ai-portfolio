FROM python:3.11-slim
WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.lock
COPY src/ /app/src/
COPY data/ /app/data/
ENV PYTHONPATH=/app/src PORT=8080
RUN useradd --create-home --uid 1001 app
USER app
EXPOSE 8080
CMD ["python", "-m", "pretax_bench.app"]
