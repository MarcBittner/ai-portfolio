# Only Podman's unit generator is taken from the package: it reads a service file and starts nothing.
FROM python:3.11-slim AS quadlet
RUN apt-get update && cd /tmp && apt-get download podman && dpkg-deb -x podman_*.deb /tmp/podman \
  && cp /tmp/podman/usr/libexec/podman/quadlet /quadlet

FROM python:3.11-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi==0.115.14" "uvicorn==0.34.3" "pyyaml==6.0.2"
COPY --from=quadlet /quadlet /usr/libexec/podman/quadlet
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn runpermit.app:app --host 0.0.0.0 --port ${PORT}"]
