FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM gradle:8.10-jdk21 AS build
WORKDIR /src
COPY build.gradle.kts settings.gradle.kts ./
COPY worker/build.gradle.kts worker/
COPY server/build.gradle.kts server/
COPY worker/src/main/ worker/src/main/
COPY server/src/main/ server/src/main/
RUN gradle --no-daemon installDist

# The full JDK, because the worker compiles the visitor's code with javac.
FROM eclipse-temurin:21-jdk
RUN useradd --uid 1001 app
WORKDIR /app
COPY --from=build /src/worker/build/install/worker/lib/ /app/worker/
COPY --from=build /src/server/build/install/server/lib/ /app/server/
COPY --from=web /web/dist/ /app/web/
COPY archive.sh /app/
ENV PORT=8080 WEB_DIST=/app/web WORKER_LIB=/app/worker
RUN sh /app/archive.sh
USER app
EXPOSE 8080
CMD ["java", "-Xmx48m", "-Xss512k", "-XX:MaxMetaspaceSize=80m", "-XX:ReservedCodeCacheSize=24m", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-XX:SharedArchiveFile=/app/server.jsa", "-cp", "/app/server/*", "blindspots.server.App"]
