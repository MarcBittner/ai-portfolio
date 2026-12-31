FROM gradle:8.14-jdk21 AS build
WORKDIR /src
COPY build.gradle settings.gradle gradle.lockfile ./
COPY src/ src/
RUN gradle --no-daemon bootJar

# a Java runtime with only the modules Spring Boot needs here
FROM eclipse-temurin:21-jdk-alpine AS runtime
RUN jlink --add-modules java.base,java.desktop,java.instrument,java.logging,java.management,java.naming,java.security.jgss,jdk.unsupported \
    --strip-debug --no-man-pages --no-header-files --output /jre

FROM alpine:3.22
COPY --from=runtime /jre /opt/jre
ENV PATH=/opt/jre/bin:$PATH
WORKDIR /app
COPY --from=build /src/build/libs/app.jar app.jar
ENV PORT=8080
USER 1001
EXPOSE 8080
CMD ["java", "-Xmx160m", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-jar", "app.jar"]
