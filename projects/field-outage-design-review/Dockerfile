FROM --platform=$BUILDPLATFORM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM --platform=$BUILDPLATFORM gradle:8.14-jdk21 AS build
WORKDIR /src
COPY build.gradle settings.gradle ./
COPY src/main/ src/main/
COPY --from=web /web/dist/ web/dist/
RUN gradle --no-daemon jar

FROM eclipse-temurin:21-jre
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /src/build/libs/field-outage-design-review.jar /app/app.jar
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["java", "-Xmx112m", "-Xss512k", "-XX:MaxMetaspaceSize=48m", "-XX:ReservedCodeCacheSize=32m", "-XX:+UseSerialGC", "-cp", "/app/app.jar", "outagereview.Main"]
