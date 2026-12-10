FROM golang:1.22-alpine AS build
WORKDIR /src
COPY go.mod ./
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/rateexplorer ./cmd/rateexplorer

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/rateexplorer /rateexplorer
ENV PORT=8080 GOMEMLIMIT=150MiB
EXPOSE 8080
USER nonroot:nonroot
HEALTHCHECK --interval=30s --timeout=3s CMD ["/rateexplorer", "healthcheck"]
ENTRYPOINT ["/rateexplorer"]
