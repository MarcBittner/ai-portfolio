# The collection is made, ranked and compared here, so the running image needs no scikit-learn.
FROM python:3.11-slim AS data
WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY src/ src/
RUN PYTHONPATH=src python -m sendcheck.build /app/build/data.sqlite

FROM python:3.11-slim
WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir -c requirements.lock fastapi uvicorn numpy
COPY src/ src/
COPY --from=data /app/build/data.sqlite build/data.sqlite
ENV PYTHONPATH=/app/src PORT=8080 SENDCHECK_DB=/app/build/data.sqlite
USER 1001
EXPOSE 8080
CMD ["python", "-m", "sendcheck"]
