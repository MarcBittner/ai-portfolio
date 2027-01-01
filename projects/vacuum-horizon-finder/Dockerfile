FROM golang:1.26-bookworm AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/vacuumhorizon . \
 && CGO_ENABLED=0 go test -c -o /out/lab.test ./internal/lab

# The two lines below match other demos on the host, so it stores PostgreSQL once.
FROM python:3.11-slim-bookworm AS base
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
USER app
RUN /usr/lib/postgresql/15/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null

# The repair run against the two servers, in the image that ships: docker build --target check .
FROM base AS check
COPY --from=build /out/lab.test /app/lab.test
RUN PG_TEMPLATE=/home/app/pg /app/lab.test

FROM base
WORKDIR /app
COPY --from=build /out/vacuumhorizon /app/vacuumhorizon
ENV PORT=8080 PG_TEMPLATE=/home/app/pg
EXPOSE 8080
CMD ["/app/vacuumhorizon"]
