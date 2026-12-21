FROM node:20-alpine AS ui
WORKDIR /ui
COPY cmd/workbench/web/package.json cmd/workbench/web/tsconfig.json ./
RUN npm install --no-audit --no-fund --no-package-lock
COPY cmd/workbench/web/src ./src
RUN npx tsc -p . --outDir /ui/out

FROM golang:1.22-alpine AS build
WORKDIR /src
COPY . .
COPY --from=ui /ui/out/app.js cmd/workbench/web/app.js
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/workbench ./cmd/workbench

FROM gcr.io/distroless/static-debian12:nonroot
COPY --from=build /out/workbench /workbench
ENV PORT=8080
EXPOSE 8080
USER nonroot:nonroot
ENTRYPOINT ["/workbench"]
