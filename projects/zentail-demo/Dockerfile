FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM --platform=$BUILDPLATFORM golang:1.22-bookworm AS adapters
ARG TARGETARCH
WORKDIR /src
COPY adapters/ ./
RUN CGO_ENABLED=0 GOOS=linux GOARCH=$TARGETARCH go build -trimpath -ldflags="-s -w" -o /out/adapterd ./cmd/adapterd

FROM python:3.12-slim-trixie
RUN mkdir -p /etc/postgresql-common \
 && echo "create_main_cluster = false" > /etc/postgresql-common/createcluster.conf \
 && apt-get update -qq \
 && apt-get install -y -qq --no-install-recommends postgresql-17 \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "psycopg[binary,pool]>=3.2" "httpx>=0.27"
COPY src/ /app/src/
COPY --from=web /web/dist /app/web/dist
COPY --from=adapters /out/adapterd /app/adapterd
COPY bin/start.sh /app/start.sh
ENV PYTHONPATH=/app/src PORT=8080 WEB_DIST=/app/web/dist
USER app
EXPOSE 8080
HEALTHCHECK --start-period=40s CMD python -c "import urllib.request,os,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT','8080'), timeout=3).status == 200 else 1)"
CMD ["/app/start.sh"]
