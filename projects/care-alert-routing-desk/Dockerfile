FROM node:22-slim AS web
WORKDIR /web
COPY web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run typecheck && npm run build

FROM gradle:8.10-jdk21 AS build
WORKDIR /src
COPY build.gradle.kts settings.gradle.kts ./
COPY src/ src/
COPY --from=web /web/dist/ src/main/resources/static/
RUN gradle --no-daemon test bootJar

FROM eclipse-temurin:21-jre
RUN useradd --uid 1001 app
WORKDIR /app
COPY --from=build /src/build/libs/app.jar /app/app.jar
USER app
ENV PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "exec java -Xmx110m -Xss512k -XX:MaxMetaspaceSize=96m -XX:ReservedCodeCacheSize=32m -XX:+UseSerialGC -XX:TieredStopAtLevel=1 -Dserver.port=${PORT} -jar /app/app.jar"]
