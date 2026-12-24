FROM --platform=$BUILDPLATFORM golang:1.27-bookworm AS go
ARG TARGETOS TARGETARCH
WORKDIR /src
ENV CGO_ENABLED=0 GOTOOLCHAIN=local GOOS=$TARGETOS GOARCH=$TARGETARCH
# Prometheus comes first, because it is the slow part and changes least.
COPY tools/ ./tools/
RUN cd tools && go build -trimpath -ldflags "-s -w" -tags netgo,remove_all_sd -o /out/ github.com/prometheus/prometheus/cmd/prometheus
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN go build -trimpath -ldflags "-s -w" -o /out/ ./cmd/fleet ./cmd/control ./cmd/keygate \
  && GOFIPS140=certified go build -trimpath -ldflags "-s -w" -o /out/ ./cmd/gateway \
  && sh web/wasm.sh

FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
COPY --from=go /src/web/public/ ./public/
RUN npm run build

FROM alpine:3.22
RUN adduser -D -u 1001 app
WORKDIR /app
COPY --from=go /out/ /app/bin/
COPY --from=go /src/plans/ /app/plans/
COPY --from=web /web/dist /app/web/dist
COPY start.sh /app/start.sh
ENV PORT=8080 WEB_DIST=/app/web/dist DATA_DIR=/tmp/keygate
USER app
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
