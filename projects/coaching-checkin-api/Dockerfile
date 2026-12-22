FROM golang:1.24-bookworm AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY cmd/ cmd/
COPY internal/ internal/
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/coaching-api ./cmd/server

FROM postgres:16-alpine
COPY --from=build /out/coaching-api /usr/local/bin/coaching-api
COPY start.sh /usr/local/bin/start.sh
ENV PORT=8080 LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai
USER postgres
EXPOSE 8080
ENTRYPOINT []
CMD ["sh", "/usr/local/bin/start.sh"]
