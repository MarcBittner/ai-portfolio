FROM gradle:8.10-jdk21 AS build
WORKDIR /src
COPY build.gradle.kts settings.gradle.kts ./
COPY src/main/ src/main/
RUN gradle --no-daemon jar

FROM eclipse-temurin:21-jre-noble
RUN useradd --uid 1001 app
WORKDIR /app
COPY --from=build /src/build/libs/app.jar /app/app.jar
USER app
ENV PORT=8080
EXPOSE 8080
CMD ["java", "-Xmx120m", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-XX:+ExitOnOutOfMemoryError", "-jar", "/app/app.jar"]
