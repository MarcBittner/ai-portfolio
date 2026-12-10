FROM --platform=$BUILDPLATFORM golang:1.22-alpine AS build
ARG TARGETOS TARGETARCH
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -trimpath -ldflags="-s -w" -o /out/onboard ./cmd/onboard

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/onboard /onboard
ENV PORT=8080
EXPOSE 8080
USER nonroot:nonroot
HEALTHCHECK --interval=30s --timeout=3s CMD ["/onboard", "healthcheck"]
ENTRYPOINT ["/onboard"]
