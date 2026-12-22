FROM golang:1.22-alpine AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/dbservice .

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/dbservice /dbservice
ENV PORT=8080
EXPOSE 8080
USER nonroot:nonroot
ENTRYPOINT ["/dbservice"]
