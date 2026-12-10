FROM node:20-alpine AS web
WORKDIR /web
RUN npm install -g --silent typescript@5.6.3
COPY cmd/fleetconsole/web/app.ts .
RUN tsc --strict --target es2020 --lib es2020,dom app.ts

FROM golang:1.22-alpine AS build
WORKDIR /src
COPY . .
COPY --from=web /web/app.js cmd/fleetconsole/web/app.js
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/fleetconsole ./cmd/fleetconsole

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/fleetconsole /fleetconsole
ENV PORT=8080
EXPOSE 8080
USER nonroot:nonroot
ENTRYPOINT ["/fleetconsole"]
