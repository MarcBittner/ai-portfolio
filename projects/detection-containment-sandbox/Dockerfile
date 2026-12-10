FROM --platform=$BUILDPLATFORM golang:1.22-alpine AS build
ARG TARGETARCH
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 GOARCH=$TARGETARCH go build -trimpath -ldflags="-s -w" -o /out/containbox ./cmd/containbox

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/containbox /containbox
ENV PORT=8080
EXPOSE 8080
USER nonroot:nonroot
HEALTHCHECK --interval=30s --timeout=3s CMD ["/containbox", "healthcheck"]
ENTRYPOINT ["/containbox"]
