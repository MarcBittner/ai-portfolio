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
COPY --from=web /web/dist/web/browser/ src/main/resources/static/
RUN mvn -B -ntp -DskipTests package

FROM eclipse-temurin:21-jre
RUN useradd --create-home --uid 1001 app
WORKDIR /app
COPY --from=build /src/target/app.jar /tmp/app.jar
# One start during the build saves the loaded classes, which halves the start on a small machine.
RUN java -Djarmode=tools -jar /tmp/app.jar extract --destination . && rm /tmp/app.jar \
 && java -XX:+UseSerialGC -XX:ArchiveClassesAtExit=app.jsa -Dspring.context.exit=onRefresh -jar app.jar
ENV PORT=8080
USER app
EXPOSE 8080
CMD ["java", "-XX:SharedArchiveFile=app.jsa", "-Xmx100m", "-Xss512k", "-XX:MaxMetaspaceSize=96m", "-XX:ReservedCodeCacheSize=32m", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-jar", "app.jar"]
