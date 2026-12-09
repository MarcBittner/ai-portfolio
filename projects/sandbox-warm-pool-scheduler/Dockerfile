FROM golang:1.23-alpine AS build
WORKDIR /src
COPY go.mod ./
COPY *.go ./
COPY web ./web
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /scheduler .

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /scheduler /scheduler
ENV PORT=8080
EXPOSE 8080
ENTRYPOINT ["/scheduler"]
