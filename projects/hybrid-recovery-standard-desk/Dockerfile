FROM golang:1.22-alpine AS build
WORKDIR /src
COPY go.mod ./
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/recoverydesk ./cmd/recoverydesk

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/recoverydesk /recoverydesk
ENV PORT=8080
EXPOSE 8080
USER nonroot:nonroot
ENTRYPOINT ["/recoverydesk"]
