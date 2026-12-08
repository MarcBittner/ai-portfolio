FROM golang:1.22-alpine AS build
WORKDIR /src
COPY go.mod ./
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/strangler ./cmd/strangler

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/strangler /strangler
ENV PORT=8080
EXPOSE 8080
USER nonroot:nonroot
HEALTHCHECK --interval=30s --timeout=3s CMD ["/strangler", "healthcheck"]
ENTRYPOINT ["/strangler"]
