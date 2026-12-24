FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM --platform=$BUILDPLATFORM gradle:8.10-jdk21 AS build
WORKDIR /src
COPY build.gradle settings.gradle ./
COPY src/ src/
COPY --from=web /web/dist/web/browser/ src/main/resources/static/
RUN gradle --no-daemon --max-workers=1 bootJar

FROM eclipse-temurin:21-jre
RUN useradd --uid 1001 app
WORKDIR /app
COPY --from=build /src/build/libs/app.jar /tmp/app.jar
# The class archive cuts the cold start: the app is stopped when idle and started by its first visitor.
RUN java -Djarmode=tools -jar /tmp/app.jar extract --destination /app && rm /tmp/app.jar \
 && java -XX:+UseSerialGC -XX:ArchiveClassesAtExit=/app/app.jsa -Dspring.context.exit=onRefresh -jar /app/app.jar
USER 1001
ENV PORT=8080
EXPOSE 8080
CMD ["java", "-Xmx110m", "-Xss512k", "-XX:MaxMetaspaceSize=96m", "-XX:ReservedCodeCacheSize=32m", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-XX:SharedArchiveFile=/app/app.jsa", "-jar", "/app/app.jar"]
