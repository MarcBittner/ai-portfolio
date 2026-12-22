FROM swift:6.0-noble AS build
WORKDIR /src
COPY Package.swift ./
COPY Sources ./Sources
COPY Tests ./Tests
RUN swift build -c release --product MoneyServer && cp .build/release/MoneyServer /MoneyServer

FROM swift:6.0-noble-slim
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /MoneyServer /app/MoneyServer
COPY web /app/web
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["/app/MoneyServer"]
