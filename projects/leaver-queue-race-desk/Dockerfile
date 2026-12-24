FROM golang:1.25-alpine AS build
WORKDIR /src
COPY go.mod ./
COPY *.go ./
COPY engine/ engine/
COPY web/ web/
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /leaverqueue .

FROM scratch
COPY --from=build /leaverqueue /leaverqueue
USER 1001
ENV PORT=8080
EXPOSE 8080
ENTRYPOINT ["/leaverqueue"]
