FROM golang:1.22-alpine AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/pavedaccess .

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/pavedaccess /pavedaccess
ENV PORT=8080
EXPOSE 8080
USER nonroot:nonroot
ENTRYPOINT ["/pavedaccess"]
