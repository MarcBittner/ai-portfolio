FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /src
COPY pom.xml ./
COPY src/ src/
COPY --from=web /web/dist src/main/resources/static/
RUN mvn -B -ntp verify

FROM eclipse-temurin:21-jre
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /src/target/app.jar app.jar
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["java", "-Xmx128m", "-Xss512k", "-XX:MaxMetaspaceSize=128m", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-jar", "app.jar"]
