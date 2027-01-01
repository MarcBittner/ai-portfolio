FROM golang:1.26 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY cmd/ cmd/
COPY internal/ internal/
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/ ./cmd/cutoffcheck ./cmd/terraform-provider-netlab

# Terraform is fetched once, at build time, and checked against its published checksum.
ARG TARGETARCH
RUN set -e; version=1.17.3; arch="${TARGETARCH:-$(dpkg --print-architecture)}"; \
    case "$arch" in \
      amd64) sum=c020da3e2b9e6ab1484119034bfe4233aa2b1669fc10e2455edded020ccd0510 ;; \
      arm64) sum=f776c79bfd8ab9c2ddef36a2a2c27b8b44f9cd0ab56f7e6ce1e39e5884a985db ;; \
      *) echo "no Terraform for $arch" >&2; exit 1 ;; \
    esac; \
    curl -fsSL -o /tmp/tf.zip "https://releases.hashicorp.com/terraform/$version/terraform_${version}_linux_$arch.zip"; \
    echo "$sum  /tmp/tf.zip" | sha256sum -c -; \
    apt-get update; apt-get install -y --no-install-recommends unzip; \
    unzip /tmp/tf.zip terraform -d /out; \
    mirror=/out/mirror/registry.terraform.io/local/netlab/1.0.0/linux_$arch; mkdir -p "$mirror"; \
    mv /out/terraform-provider-netlab "$mirror/terraform-provider-netlab_v1.0.0"; \
    printf 'provider_installation {\n  filesystem_mirror {\n    path = "/opt/lab/mirror"\n  }\n}\n' > /out/mirror/terraform.rc

FROM python:3.11-slim
COPY --from=build /out/ /opt/lab/
COPY network/ /opt/lab/network/
ENV PORT=8080 NETWORK_DIR=/opt/lab/network TERRAFORM=/opt/lab/terraform PROVIDER_MIRROR=/opt/lab/mirror WORK_DIR=/tmp/cutoffcheck GOMEMLIMIT=40MiB
USER nobody
EXPOSE 8080
CMD ["/opt/lab/cutoffcheck", "serve"]
