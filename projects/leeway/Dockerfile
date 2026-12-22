FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.12-slim AS build
WORKDIR /app
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 LEEWAY_ROOT=/app
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends curl ca-certificates >/dev/null && python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
COPY pyproject.toml ./
RUN python -c 'import tomllib;print("\n".join(tomllib.load(open("pyproject.toml","rb"))["project"]["dependencies"]))' > requirements.txt && pip install -q -r requirements.txt
# The public data files are downloaded here and checked against the checksums in the adapters. They are never committed.
COPY adapters/ adapters/
COPY src/leeway/__init__.py src/leeway/adapter.py src/leeway/cut.py src/leeway/
RUN PYTHONPATH=src python -c 'from pathlib import Path; from leeway import adapter; [adapter.fetch(adapter.load(a), Path("raw")) for a in sorted(Path("adapters").glob("*.yaml"))]'
COPY src/ src/
COPY data/ data/
RUN pip install -q --no-deps . && leeway build --raw raw --out artifacts

FROM python:3.12-slim
WORKDIR /app
ENV PATH=/opt/venv/bin:$PATH LEEWAY_ROOT=/app PYTHONUNBUFFERED=1 OMP_NUM_THREADS=2
COPY --from=build /opt/venv /opt/venv
COPY --from=build /app/artifacts artifacts/
COPY adapters/ adapters/
COPY data/ data/
COPY --from=web /web/dist web/dist/
RUN useradd --system --uid 10001 leeway
USER leeway
EXPOSE 8080
CMD ["leeway", "serve"]
