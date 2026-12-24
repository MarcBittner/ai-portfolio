FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build && cp node_modules/@foundry-rs/anvil-linux-*/bin/anvil /anvil

FROM gradle:8.14-jdk21 AS build
WORKDIR /src
COPY build.gradle settings.gradle gradle.lockfile ./
COPY src/main/ src/main/
COPY --from=web /web/dist/ src/main/resources/static/
RUN gradle --no-daemon bootJar && java -Djarmode=tools -jar build/libs/app.jar extract --destination /out

FROM eclipse-temurin:21-jre-noble
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-16 && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=web /anvil /app/anvil
COPY --from=build /out/ /app/
COPY start.sh /app/start.sh
ENV PORT=8080 ANVIL_BIN=/app/anvil
USER app
RUN /usr/lib/postgresql/16/bin/initdb -D /home/app/pg -U app --auth=trust --no-sync --wal-segsize=1 >/dev/null
EXPOSE 8080
CMD ["sh", "/app/start.sh"]
