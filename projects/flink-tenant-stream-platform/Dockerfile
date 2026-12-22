FROM --platform=$BUILDPLATFORM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /src
COPY pom.xml .
RUN mvn -q -B dependency:go-offline
COPY src ./src
RUN mvn -q -B package dependency:copy-dependencies -DincludeScope=runtime

FROM eclipse-temurin:17-jre
WORKDIR /app
COPY --from=build /src/target/dependency ./lib
COPY --from=build /src/target/app.jar ./lib/app.jar
RUN useradd -r app
USER app
ENV PORT=8080
EXPOSE 8080
CMD ["java", "-Xms64m", "-Xmx180m", "-Xss512k", "-XX:+UseSerialGC", "-XX:MaxMetaspaceSize=140m", "-XX:ReservedCodeCacheSize=48m", "-XX:+ExitOnOutOfMemoryError", "-Dorg.slf4j.simpleLogger.defaultLogLevel=warn", "-Dorg.slf4j.simpleLogger.log.org.apache.flink.runtime.checkpoint=error", "-cp", "lib/*", "platform.App"]
