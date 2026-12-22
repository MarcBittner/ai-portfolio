FROM golang:1.22-alpine AS build
WORKDIR /src
COPY go.mod ./
COPY cmd ./cmd
COPY internal ./internal
COPY docs ./docs
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/maskd ./cmd/maskd

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/maskd /maskd
ENV PORT=8080
EXPOSE 8080
USER nonroot:nonroot
HEALTHCHECK --interval=30s --timeout=3s CMD ["/maskd", "healthcheck"]
ENTRYPOINT ["/maskd"]
