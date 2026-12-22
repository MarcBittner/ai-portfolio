FROM golang:1.22-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY cmd/ cmd/
COPY internal/ internal/
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM postgres:16-alpine
RUN adduser -D -u 1001 app
COPY --from=build /out/server /app/server
COPY start.sh /app/start.sh
ENV PORT=8080
USER app
RUN initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
ENTRYPOINT []
CMD ["sh", "/app/start.sh"]
