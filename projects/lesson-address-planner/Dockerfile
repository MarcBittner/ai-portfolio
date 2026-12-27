FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM golang:1.25-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY main.go ./
COPY internal/ internal/
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /lessonaddress .

FROM alpine:3.22
RUN adduser -D -u 1001 app
COPY --from=build /lessonaddress /usr/local/bin/lessonaddress
COPY --from=web /web/dist /app/web/dist
ENV PORT=8080 WEB_DIST=/app/web/dist
USER app
EXPOSE 8080
CMD ["lessonaddress"]
