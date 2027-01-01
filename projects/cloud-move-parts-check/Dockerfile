# The plans are computed here, with the real providers and no cloud account.
FROM python:3.11-slim AS plans
ARG TARGETARCH
WORKDIR /build
COPY scripts/fetch.py scripts/compute_plans.py scripts/
RUN python scripts/fetch.py tofu "${TARGETARCH:-amd64}" /opt/bin && python scripts/fetch.py flux "${TARGETARCH:-amd64}" /opt/bin
COPY infra/ infra/
# The providers are downloaded into a temporary folder and gone when this step ends.
RUN TOFU=/opt/bin/tofu python scripts/compute_plans.py infra /build/plans.json

FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir --require-hashes -r requirements.lock
COPY --from=plans /opt/bin/flux /usr/local/bin/flux
COPY --from=plans /build/plans.json /app/build/plans.json
COPY src/ src/
COPY gitops/ gitops/
COPY infra/ infra/
COPY docs/flux-run.tx[t] docs/
ENV PYTHONPATH=/app/src APP_ROOT=/app PLANS=/app/build/plans.json PORT=8080
USER app
EXPOSE 8080
CMD ["python", "-m", "cloudmove"]
