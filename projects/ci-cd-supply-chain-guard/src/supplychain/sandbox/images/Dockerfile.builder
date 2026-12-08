FROM ghcr.io/example-org/linux-builder:latest
RUN useradd --create-home builder
USER builder
WORKDIR /work
