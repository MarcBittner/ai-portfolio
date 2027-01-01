# The registry and the 180-case count are made here with the real tools. The running app only reads them,
# because MLflow with scikit-learn alone already takes most of a 256 MB container.
FROM python:3.11-slim AS count
WORKDIR /build
ENV PYTHONPATH=/build/src OLD_PYTHON=/oldlib/bin/python GIT_PYTHON_REFRESH=quiet
# The older library the first eight versions were saved with.
RUN python -m venv /oldlib && /oldlib/bin/pip install --no-cache-dir -q scikit-learn==1.5.2 mlflow-skinny==3.19.0 \
    sqlalchemy==2.1.10 alembic==1.20.1 numpy==2.2.6 pandas==2.3.3 scipy==1.15.3
RUN pip install --no-cache-dir -q scikit-learn==1.9.1 mlflow-skinny==3.19.0 sqlalchemy==2.1.10 alembic==1.20.1 \
    numpy==2.4.6 pandas==3.1.2
COPY src/ src/
COPY terraform/ terraform/
RUN python -m modelback.build /build/registry

FROM python:3.11-slim
RUN pip install --no-cache-dir -q fastapi==0.115.14 uvicorn==0.35.0 && useradd --create-home --uid 1001 app
WORKDIR /app
COPY src/ src/
COPY --from=count /build/registry/results.json results.json
ENV PYTHONPATH=/app/src PORT=8080 RESULTS=/app/results.json
USER app
EXPOSE 8080
CMD ["python", "-m", "modelback"]
