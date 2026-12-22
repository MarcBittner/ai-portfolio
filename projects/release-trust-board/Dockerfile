FROM golang:1.22-alpine AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/trustboard ./cmd/trustboard

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/trustboard /trustboard
ENV PORT=8080
EXPOSE 8080
USER nonroot:nonroot
HEALTHCHECK --interval=30s --timeout=3s CMD ["/trustboard", "healthcheck"]
ENTRYPOINT ["/trustboard"]
