FROM python:3.11-slim
WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 DATA_DB=/app/shop.duckdb
# The shop is made and counted once, here, so the running container only reads it.
RUN python -m nextdollar.data "$DATA_DB"
RUN useradd --uid 1001 app
USER app
EXPOSE 8080
CMD ["python", "-m", "nextdollar"]
