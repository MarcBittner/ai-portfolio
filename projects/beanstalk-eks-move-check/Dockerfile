# The C# service, published for the target machine with its own trimmed runtime.
FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:10.0 AS service
ARG TARGETARCH
COPY service/ /source/
RUN dotnet publish /source -c Release -o /out -r linux-$([ "$TARGETARCH" = arm64 ] && echo arm64 || echo x64) \
    --self-contained -p:PublishTrimmed=true -p:TrimMode=partial -p:DebugType=none

FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS validator
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=linux GOARCH=$TARGETARCH go install -ldflags="-s -w" \
    github.com/yannh/kubeconform/cmd/kubeconform@v0.7.0 \
 && cp "$(find /go/bin -name kubeconform -type f)" /kubeconform

FROM python:3.11-slim-bookworm AS schemas
RUN python - <<'PY'
import pathlib, urllib.request
out = pathlib.Path("/schemas")
out.mkdir()
core = "https://raw.githubusercontent.com/yannh/kubernetes-json-schema/master/v1.34.0-standalone-strict/"
for name in ("serviceaccount-v1", "configmap-v1", "deployment-apps-v1", "service-v1", "ingress-networking-v1",
             "horizontalpodautoscaler-autoscaling-v2", "cronjob-batch-v1"):
    (out / f"{name}.json").write_bytes(urllib.request.urlopen(core + name + ".json").read())
crd = ("https://raw.githubusercontent.com/datreeio/CRDs-catalog/main/"
       "secrets-store.csi.x-k8s.io/secretproviderclass_v1.json")
(out / "secretproviderclass-secrets-store-v1.json").write_bytes(urllib.request.urlopen(crd).read())
PY

FROM python:3.11-slim-bookworm AS base
RUN apt-get update && apt-get install -y --no-install-recommends nginx-light tzdata && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pyyaml>=6.0"
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=service /out /app/service
COPY --from=validator /kubeconform /usr/local/bin/kubeconform
COPY --from=schemas /schemas /app/schemas
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 DOTNET_EnableDiagnostics=0

# Terraform stays in this stage: the running app only carries the list of modules that passed.
FROM base AS terraform
ARG TARGETARCH
RUN python - <<'PY'
import io, os, platform, urllib.request, zipfile
arch = "arm64" if platform.machine() == "aarch64" else "amd64"
url = f"https://releases.hashicorp.com/terraform/1.14.0/terraform_1.14.0_linux_{arch}.zip"
zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(url).read())).extract("terraform", "/usr/local/bin")
os.chmod("/usr/local/bin/terraform", 0o755)
PY
RUN python -m movecheck.validate_all /validated-modules.txt

FROM base AS app
COPY --from=terraform /validated-modules.txt /app/validated-modules.txt
USER app
EXPOSE 8080
CMD ["python", "-m", "movecheck"]

FROM app AS test
USER root
RUN pip install --no-cache-dir "pytest>=8" "ruff>=0.5" "httpx>=0.27"
COPY pyproject.toml /app/
COPY tests/ /app/tests/
USER app
RUN ruff check --no-cache src tests && pytest -q -p no:cacheprovider

# A plain "docker build" gives the app, not the test stage.
FROM app
