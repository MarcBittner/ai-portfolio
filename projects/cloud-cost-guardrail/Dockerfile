FROM golang:1.22-alpine AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/guardrail ./cmd/guardrail

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/guardrail /guardrail
ENV PORT=8080
EXPOSE 8080
USER nonroot:nonroot
ENTRYPOINT ["/guardrail"]
