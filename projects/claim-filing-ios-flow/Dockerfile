FROM swift:6.0-noble AS build
WORKDIR /src
COPY Package.swift ./
COPY Sources ./Sources
COPY Tests ./Tests
RUN swift build -c release --product ClaimServer && cp .build/release/ClaimServer /ClaimServer

FROM swift:6.0-noble-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /ClaimServer /app/ClaimServer
COPY web /app/web
ENV PORT=8080 LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai
USER app
EXPOSE 8080
CMD ["/app/ClaimServer"]
