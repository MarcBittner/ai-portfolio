FROM gradle:8.14-jdk21 AS build
WORKDIR /src
COPY build.gradle settings.gradle gradle.lockfile ./
COPY src/ src/
RUN gradle --no-daemon bootJar

FROM eclipse-temurin:21-jre-alpine
WORKDIR /app
COPY --from=build /src/build/libs/app.jar app.jar
ENV PORT=8080
USER 1001
EXPOSE 8080
CMD ["java", "-Xmx160m", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-jar", "app.jar"]
