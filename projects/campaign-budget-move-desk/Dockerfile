FROM gradle:8.10-jdk21 AS build
WORKDIR /src
COPY build.gradle settings.gradle gradle.lockfile ./
COPY src/main src/main
RUN gradle --no-daemon -q bootJar

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /src/build/libs/app.jar /tmp/app.jar
# The class archive is written by the same Java that later reads it. With it the server starts about a second sooner on half a CPU.
RUN java -Djarmode=tools -jar /tmp/app.jar extract --destination /app \
 && rm /tmp/app.jar \
 && java -XX:+UseSerialGC -XX:ArchiveClassesAtExit=app.jsa -Dspring.context.exit=onRefresh -jar app.jar
USER 10001
ENV PORT=8080
EXPOSE 8080
CMD ["java", "-XX:SharedArchiveFile=app.jsa", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-Xmx112m", "-Xss512k", "-XX:MaxMetaspaceSize=72m", "-XX:ReservedCodeCacheSize=32m", "-XX:+ExitOnOutOfMemoryError", "-jar", "app.jar"]
