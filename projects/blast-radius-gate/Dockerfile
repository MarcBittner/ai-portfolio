FROM golang:1.22-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/blastgate ./cmd/blastgate

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/blastgate /blastgate
ENV PORT=8080
EXPOSE 8080
USER nonroot:nonroot
HEALTHCHECK --interval=30s --timeout=3s CMD ["/blastgate", "healthcheck"]
ENTRYPOINT ["/blastgate"]
