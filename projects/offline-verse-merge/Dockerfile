FROM --platform=$BUILDPLATFORM golang:1.26-alpine AS build
ARG TARGETOS TARGETARCH
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY cmd/ ./cmd/
COPY internal/ ./internal/
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -trimpath -ldflags="-s -w" -o /out/versemerge ./cmd/versemerge

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/versemerge /versemerge
ENV PORT=8080 TMPDIR=/tmp GOMEMLIMIT=180MiB
EXPOSE 8080
USER nonroot:nonroot
ENTRYPOINT ["/versemerge"]
